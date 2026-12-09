"""tools/bargain/nash.py (#149): n-person Nash bargaining over indivisible ZIPs, with a disagreement point d, each person's territory kept in one piece.

    maximise  sum_i log(g_i - d_i)    g_i = sum of u_i(z) over the contested ZIPs i is given, g_i > d_i for everyone, nothing clipped.

`U[i, z]` is the archived utility (nway/model.py `utilities`), `cand[z]` the people who may be given z, `adj` the ZIP adjacency M1 is judged on,
`base[i]` the ZIPs person i already owns in the channel (decided before the bargaining: they connect a winner's ZIPs and are never moved).

M1 (the territory is one piece) is kept as "the pieces of a person never go up": a move is taken only if the person's territory (base + won) has
no more pieces than before, or one piece when it had none.  A person whose base is already in several pieces keeps those and gains no new one.
td/audit.py judges the result afterwards on the whole channel; this file's rule is what the search keeps, not the verdict.

Four answers, in this order:
  1. relaxation: the LP max t s.t. g_i - d_i >= t (ZIPs split, no contiguity).  t below -LP_TOL says the reserves cannot all be met; INFEASIBLE is declared only when the LP's dual
     weights y >= 0 are a certificate in the ORIGINAL coefficients, in exact arithmetic: sum_z max_i y_i u_iz - y.d < 0 (every fractional allocation then breaks a reserve).  HiGHS
     drops coefficients below its tolerance after scaling, so a negative t without that certificate is NUMERICALLY UNCERTAIN, never INFEASIBLE.
  2. few enough assignments (<= ENUM_LIMIT): all of them, the best by the TRUE objective sum log(g_i - d_i) among those with every g_i > d_i (strictly, no margin) whose territories pass
     the M1 rule: OPTIMAL (exact).  A float slack within a rounding bound (rounding_bounds) of 0 is not trusted either way: it counts only when an exact recomputation (Fractions, from the
     original sales when `exact` is given) proves every g_i > d_i.  When none has: INFEASIBLE if every allocation's smallest slack is below minus the bound (proved), NUMERICALLY UNCERTAIN when
     one is within it (a tie; nothing is shipped).
  3. otherwise a seeded growth along the adjacency from the bases, then single-ZIP moves while the objective rises: LOCAL (a local optimum of single
     moves, NO optimality proof; the note says so), or NOT FOUND when the relaxation can meet the reserves but the search did not, or NUMERICALLY UNCERTAIN
     when the relaxation's own slack is within LP_TOL of 0 or the allocation's exact slack is not strictly positive.
The objective ranks feasible allocations by the true sum log(g_i - d_i).  An allocation that breaks a reserve (g_i - d_i <= 0) is ranked below every feasible one by (how many reserves are
broken, the total shortfall) and only then by the logs of the others: that is the search's way out of infeasibility, never a margin on feasibility.  An allocation is feasible only when
every g_i - d_i > 0 (strictly) EXACTLY, in the dollars of the input.
"""
import math
import random
from fractions import Fraction

import numpy as np
from scipy.optimize import linprog

LP_TOL = 1e-7         # the LP's own accuracy (HiGHS primal feasibility), on the scaled values: a relaxation slack below -LP_TOL says the reserves cannot be met (to be certified)
UNCERTAIN = "NUMERICALLY UNCERTAIN"
LOCAL_NOTE = "LOCAL: no optimality proof"
ENUM_LIMIT = 200_000
MAX_M1_CHECKS = 200_000
MAX_EXACT = 2000       # allocations inside the rounding band that are rechecked exactly; more than that is a tie nothing can settle
GAIN_TOL = 1e-12
DEFICIT_TOL = 1e-12    # float noise of a total shortfall on the scaled values
RESTARTS = 8           # random-seeded restarts after the first growth (random.Random(0): a rerun is the same)
EPS = float(np.finfo(float).eps)


def rounding_bounds(Us, ds):
    """Per person, a bound on the float error of g_i - d_i on the scaled values: (K + 16) eps (sum_z |u_iz| + |d_i|).  A float slack beyond it has its true sign."""
    return (Us.shape[1] + 16) * EPS * (np.abs(Us).sum(1) + np.abs(ds))


def term(x):
    """(broken, shortfall, log) of one slack x: a reserve at or below 0 is broken (1, -x, 0); a met one has its true log."""
    return (1, -x, 0.0) if x <= 0 else (0, 0.0, math.log(x))


def score(g, d):
    """(-reserves broken, -total shortfall, sum of the logs of the others) of an allocation's gains: larger is better, the logs of a feasible one are the Nash objective."""
    t = [term(x) for x in np.asarray(g, float) - np.asarray(d, float)]
    return (-sum(a for a, _, _ in t), -sum(b for _, b, _ in t), sum(c for _, _, c in t))


def better(a, b):
    """score a beats score b: lexicographic, the float noise of the last two parts ignored."""
    if a[0] != b[0]:
        return a[0] > b[0]
    if abs(a[1] - b[1]) > DEFICIT_TOL:
        return a[1] > b[1]
    return a[2] > b[2] + GAIN_TOL


class Exact:
    """The utilities and reserves in exact arithmetic.  `exact` is (U, d) as Fractions built from the original sales (or a zero-argument function returning it); without it
    the floats given are taken as they are (Fraction(float) is exact)."""

    def __init__(self, U, d, exact=None):
        self._src, self._exact, self.U, self.d = (U, d), exact, None, None

    def load(self):
        if self.U is None:
            ex = self._exact() if callable(self._exact) else self._exact
            self.U, self.d = ex if ex is not None else ([[Fraction(float(x)) for x in row] for row in self._src[0]], [Fraction(float(x)) for x in self._src[1]])
        return self.U, self.d

    def slacks(self, owner_of_k):
        """[g_i - d_i] exactly, `owner_of_k[k]` the person of node k."""
        U, d = self.load()
        g = [Fraction(0)] * len(d)
        for k, i in enumerate(owner_of_k):
            g[i] += U[i][k]
        return [g[i] - d[i] for i in range(len(d))]

    def strictly_met(self, owner_of_k):
        return all(s > 0 for s in self.slacks(owner_of_k))

    def certifies(self, C, y):
        """True when y >= 0 (not all 0) gives sum_z max over the candidates of z of y_i u_iz - y.d < 0 exactly: then no allocation, fractional ones included, meets every g_i >= d_i."""
        U, d = self.load()
        n, K = C.shape
        yf = [Fraction(max(float(v), 0.0)) for v in y]
        if not any(yf):
            return False
        ub = sum(max(yf[i] * U[i][z] for i in range(n) if C[i, z]) for z in range(K)) - sum(yf[i] * d[i] for i in range(n))
        return ub < 0


class Result:
    """owner {z: person index} or None, status, g (scaled-back), feasible (every g_i > d_i), m1 (the rule above kept), best slack t of the relaxation."""

    def __init__(self, owner, status, g=None, feasible=False, m1=True, t=None, note=""):
        self.owner, self.status, self.g, self.feasible, self.m1, self.t, self.note = owner, status, g, feasible, m1, t, note


# ------------------------------------------------------------------ pieces of a territory (the M1 rule)
class Pieces:
    """Counts the pieces of base[i] + a set of won ZIPs without walking base: base's components are labelled once."""

    def __init__(self, adj, base):
        self.adj = adj
        self.comp = []
        self.n_base = []
        for zs in base:
            lab, k = {}, 0
            for s in sorted(zs):
                if s in lab:
                    continue
                lab[s], todo = k, [s]
                while todo:
                    a = todo.pop()
                    for b in adj.get(a, ()):
                        if b in zs and b not in lab:
                            lab[b] = k
                            todo.append(b)
                k += 1
            self.comp.append(lab)
            self.n_base.append(k)

    def count(self, i, won):
        """Pieces of base[i] + `won` (a set of ZIPs not in base[i])."""
        parent = {}

        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
        lab = self.comp[i]
        for k in range(self.n_base[i]):
            find(("c", k))
        for z in won:
            find(("z", z))
            for w in self.adj.get(z, ()):
                if w in won:
                    union(("z", z), ("z", w))
                elif w in lab:
                    union(("z", z), ("c", lab[w]))
        return len({find(a) for a in list(parent)})


def m1_excess(pieces, won):
    """The pieces above the rule, summed over people: a person may have as many as their base had (one, from none).  0 is the rule kept."""
    return sum(max(0, pieces.count(i, w) - max(pieces.n_base[i], 1)) for i, w in enumerate(won))


def m1_rule(pieces, won):
    return m1_excess(pieces, won) == 0


# ------------------------------------------------------------------ the relaxation
def relaxation(U, C, d):
    """(t, y): the best common slack t of g_i - d_i over fractional assignments (no contiguity) and the LP's dual weights y_i >= 0 of the reserves (a candidate certificate, see
    Exact.certifies; HiGHS's word is not the proof).  U, d scaled; C[i, z] who may take z."""
    n, K = U.shape
    pairs = [(i, z) for i in range(n) for z in range(K) if C[i, z]]
    nv = len(pairs) + 1
    c = np.zeros(nv)
    c[-1] = -1.0
    A_ub = np.zeros((n, nv))
    for v, (i, z) in enumerate(pairs):
        A_ub[i, v] = -U[i, z]
    A_ub[:, -1] = 1.0
    A_eq = np.zeros((K, nv))
    for v, (i, z) in enumerate(pairs):
        A_eq[z, v] = 1.0
    res = linprog(c, A_ub=A_ub, b_ub=-np.asarray(d, float), A_eq=A_eq, b_eq=np.ones(K), bounds=[(0, 1)] * len(pairs) + [(None, None)],
                  method="highs-ds", options={})
    if res.status != 0:
        raise RuntimeError(f"relaxation: linprog status {res.status}: {res.message}")
    return float(-res.fun), -np.asarray(res.ineqlin.marginals, float)


# ------------------------------------------------------------------ all assignments
def enumerate_best(U, C, d, nodes, adj, pieces, ex=None, scale=1.0):
    """(owner, True, m1) of the best of every assignment: the best by the true objective sum log(g_i - d_i) among those with every g_i > d_i (strictly, exactly) whose territories keep
    the M1 rule; if every such assignment breaks the rule, the one with fewest pieces above it (the best objective among them) is returned with m1 False.  None with every g_i > d_i:
    (None, tie, True), `tie` whether some allocation is within the rounding bound of a reserve (or more than MAX_EXACT of them) without an exact proof that it is met.
    U, d are the scaled values (the dollars over `scale`); `ex` the Exact of the original coefficients, in dollars."""
    n, K = U.shape
    ex = ex or Exact(U, d)
    cands = [np.flatnonzero(C[:, z]) for z in range(K)]
    sizes = [len(c) for c in cands]
    total = math.prod(sizes)
    digit = np.zeros((total, K), dtype=np.int8)
    stride = 1
    for z in range(K):
        digit[:, z] = (np.arange(total) // stride) % sizes[z]
        stride *= sizes[z]
    P = np.zeros((total, K), dtype=np.int16)
    for z in range(K):
        P[:, z] = cands[z][digit[:, z]]
    Uc = U[P, np.arange(K)[None, :]]
    g = np.stack([(Uc * (P == i)).sum(1) for i in range(n)], axis=1)
    slack = g - np.asarray(d)[None, :]
    bound = rounding_bounds(U, np.asarray(d, float))
    sure = (slack > bound[None, :]).all(1)                          # every reserve met by more than the rounding error: its sign is true
    band = np.flatnonzero(~sure & (slack >= -bound[None, :]).all(1))   # some reserve within the rounding error of 0 (none below it): the float cannot say
    V = {}
    for a in np.flatnonzero(sure):
        V[int(a)] = float(np.log(slack[a]).sum())
    tie = False
    if len(band) > MAX_EXACT:
        tie = True
    else:
        for a in band:
            sl = ex.slacks(P[a])
            if all(x > 0 for x in sl):
                V[int(a)] = sum(math.log(float(x) / scale) for x in sl)
            else:
                tie = True
    if not V:
        return None, tie, True
    order = sorted(V, key=lambda a: (-V[a], a))                      # ties by index
    least = None
    for a in order[:MAX_M1_CHECKS]:
        won = [set() for _ in range(n)]
        for z in range(K):
            won[P[a, z]].add(nodes[z])
        e = m1_excess(pieces, won)
        if e == 0:
            return {nodes[z]: int(P[a, z]) for z in range(K)}, True, True
        if least is None or e < least[0]:
            least = (e, a)
    a = least[1]
    return {nodes[z]: int(P[a, z]) for z in range(K)}, True, False


# ------------------------------------------------------------------ growth and single moves
def grow(C, U, nodes, adj, base_owner, rng=None):
    """A first allocation: every contested ZIP to the person whose territory (base or grown) it touches first, ties to the lowest index; a ZIP no one's
    territory reaches seeds the people with no territory yet (their best ZIP of its piece), or else the lowest index that may take it.  With `rng`
    (a random.Random, for the restarts) the ties and the seeds are drawn instead."""
    pick = (lambda a, b: a < b) if rng is None else (lambda a, b: rng.random() < 0.5)
    n, K = U.shape
    at = {z: k for k, z in enumerate(nodes)}
    own = {}
    full = dict(base_owner)
    frontier = sorted(full, key=str)
    while frontier:
        claim = {}
        for w in frontier:
            for z in sorted(adj.get(w, ()), key=str):
                k = at.get(z)
                if k is not None and z not in own and C[full[w], k] and (z not in claim or pick(full[w], claim[z])):
                    claim[z] = full[w]
        own.update(claim)
        full.update(claim)
        frontier = sorted(claim, key=str)
    left = [z for z in nodes if z not in own]
    seen = set()
    for s in left:
        if s in seen:
            continue
        piece, todo = [s], [s]
        seen.add(s)
        while todo:
            a = todo.pop()
            for b in sorted(adj.get(a, ()), key=str):
                if b in at and b not in own and b not in seen:
                    seen.add(b)
                    piece.append(b)
                    todo.append(b)
        have = {i for i in full.values()}
        seeds = {}
        for i in range(n):
            if i in have:
                continue
            mine = [z for z in piece if C[i, at[z]] and z not in seeds]
            if mine:
                seeds[max(mine, key=lambda z: (U[i, at[z]], str(z))) if rng is None else rng.choice(mine)] = i
        if not seeds:
            i = min(i for i in range(n) if any(C[i, at[z]] for z in piece))
            seeds[min(piece, key=lambda z: (-U[i, at[z]], str(z)))] = i
        own.update(seeds)
        full.update(seeds)
        frontier = sorted(seeds, key=str)
        while frontier:
            claim = {}
            for w in frontier:
                for z in sorted(adj.get(w, ()), key=str):
                    k = at.get(z)
                    if k is not None and z in piece and z not in own and C[full[w], k] and (z not in claim or pick(full[w], claim[z])):
                        claim[z] = full[w]
            own.update(claim)
            full.update(claim)
            frontier = sorted(claim, key=str)
        for z in piece:                                   # a ZIP none of the seeds' persons may take: its lowest candidate
            if z not in own:
                own[z] = min(i for i in range(n) if C[i, at[z]])
                full[z] = own[z]
    return own


def ascent(U, C, d, nodes, adj, pieces, base_owner, own):
    """Single-ZIP moves, a ZIP at a time in `nodes` order, to the candidate that raises the objective most (a person whose territory it touches, or any
    candidate with none), while the M1 rule holds for both; repeated until no move raises it (fewer reserves broken, then less shortfall, then a larger sum of logs by more than GAIN_TOL and the float noise).  `own` {z: i} is changed in place."""
    n, K = U.shape
    at = {z: k for k, z in enumerate(nodes)}
    d = np.asarray(d, float)
    won = [set() for _ in range(n)]
    for z, i in own.items():
        won[i].add(z)
    full = dict(base_owner)
    full.update(own)
    g = np.array([sum(U[i, at[z]] for z in won[i]) for i in range(n)])
    n_have = np.zeros(n, int)
    for i in full.values():
        n_have[i] += 1
    before = [pieces.count(i, won[i]) for i in range(n)]
    moved = True
    while moved:
        moved = False
        for z in nodes:
            k = at[z]
            i = own[z]
            best, bj = (0, 0.0, 0.0), None
            for j in np.flatnonzero(C[:, k]):
                if j == i or not (n_have[j] == 0 or any(full.get(w) == j for w in adj.get(z, ()))):
                    continue
                new = [a + b for a, b in zip(term(g[j] + U[j, k] - d[j]), term(g[i] - U[i, k] - d[i]))]
                old = [a + b for a, b in zip(term(g[j] - d[j]), term(g[i] - d[i]))]
                # the move's gain, lexicographic: reserves broken (fewer), shortfall (less), the logs (more); the float noise of the last two is not a gain
                gain = (old[0] - new[0], old[1] - new[1] if abs(old[1] - new[1]) > DEFICIT_TOL else 0.0,
                        new[2] - old[2] if abs(new[2] - old[2]) > GAIN_TOL + 1e-12 * max(abs(new[2]), abs(old[2])) else 0.0)
                if gain > best:
                    wi, wj = won[i] - {z}, won[j] | {z}
                    if pieces.count(i, wi) <= max(before[i], 1) and pieces.count(j, wj) <= max(before[j], 1):
                        best, bj = gain, int(j)
            if bj is not None:
                j = bj
                won[i].discard(z)
                won[j].add(z)
                g[i] -= U[i, k]
                g[j] += U[j, k]
                n_have[i] -= 1
                n_have[j] += 1
                own[z] = full[z] = j
                before[i] = pieces.count(i, won[i])
                before[j] = pieces.count(j, won[j])
                moved = True
    return own


# ------------------------------------------------------------------ the entry point
def solve(U, cand, d, nodes, adj, base, exact=None):
    """Result for one state and channel.  U (people x nodes) and d (people) in dollars of utility, cand (people x nodes) booleans, nodes the contested ZIPs,
    adj {zip: neighbours}, base [set of ZIPs each person already owns in the channel, outside `nodes`].  `exact` (optional) is (U, d) as Fractions computed from the
    original sales, or a function returning it: the strict g > d and the INFEASIBLE certificate are checked on it (default: the floats given, taken exactly)."""
    U = np.asarray(U, float)
    d = np.asarray(d, float)
    C = np.asarray(cand, bool)
    n, K = U.shape
    scale = float(U.max()) if U.size and U.max() > 0 else 1.0
    Us, ds = U / scale, d / scale
    if K == 0:
        return Result({}, "OPTIMAL", g=np.zeros(n), feasible=True, t=0.0)
    if not C.any(0).all():
        raise ValueError("a contested ZIP has no candidate")
    ex = Exact(U, d, exact)
    t, y = relaxation(Us, C, ds)
    if t < -LP_TOL:
        if ex.certifies(C, y):
            return Result(None, "INFEASIBLE", t=t * scale, note="the reserves cannot all be met even when ZIPs are split")
        return Result(None, UNCERTAIN, t=t * scale, note="the relaxation says the reserves cannot be met, but its dual weights do not prove it in the original coefficients: not settled")
    pieces = Pieces(adj, base)
    if math.prod(int(c) for c in C.sum(0)) <= ENUM_LIMIT:
        own, tie, m1 = enumerate_best(Us, C, ds, nodes, adj, pieces, ex, scale)
        if own is None:
            if tie:
                return Result(None, UNCERTAIN, t=t * scale, note="the best allocation is within float noise of a reserve: g > d cannot be settled")
            return Result(None, "INFEASIBLE", t=t * scale, note="no allocation of the ZIPs meets every reserve (the ZIPs do not split)")
        g = _gains(U, nodes, own)
        if not ex.strictly_met([own[z] for z in nodes]):         # not strictly positive in the exact arithmetic: a tie, not a proof
            return Result(None, UNCERTAIN, t=t * scale, note="the best allocation is within float noise of a reserve: g > d cannot be settled")
        return Result(own, "OPTIMAL", g=g, feasible=True, m1=m1, t=t * scale)
    base_owner = {z: i for i, zs in enumerate(base) for z in zs}
    rng = random.Random(0)
    best = None
    for start in range(1 + RESTARTS):                          # the growth, then seeded restarts, the best objective wins
        own = ascent(Us, C, ds, nodes, adj, pieces, base_owner, grow(C, Us, nodes, adj, base_owner, None if start == 0 else rng))
        v = score(_gains(Us, nodes, own), ds)
        if best is None or better(v, best[0]):
            best = (v, own)
    own = best[1]
    g = _gains(U, nodes, own)
    feas = ex.strictly_met([own[z] for z in nodes])            # strictly, exactly, in the dollars of the input
    won = [{z for z, i in own.items() if i == p} for p in range(n)]
    tie = bool(((g - d) / scale >= -rounding_bounds(Us, ds)).all())      # no reserve below the rounding error: a miss here may be a tie
    status, note = ("LOCAL", LOCAL_NOTE) if feas else (UNCERTAIN, "the relaxation's slack is within its accuracy of 0 or the best allocation within float noise of a reserve, and the search found nothing: g > d cannot be settled") \
        if t <= LP_TOL or tie else ("NOT FOUND", "the relaxation meets the reserves, the search did not find an allocation that does")
    return Result(own if feas else None, status, g=g, feasible=feas, m1=m1_rule(pieces, won), t=t * scale, note=note)


def _gains(U, nodes, own):
    g = np.zeros(U.shape[0])
    for k, z in enumerate(nodes):
        g[own[z]] += U[own[z], k]
    return g
