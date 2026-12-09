"""tools/bargain/nash.py (#149): n-person Nash bargaining over indivisible ZIPs, with a disagreement point d, each person's territory kept in one piece.

    maximise  sum_i log(g_i - d_i)    g_i = sum of u_i(z) over the contested ZIPs i is given, g_i > d_i for everyone, nothing clipped.

`U[i, z]` is the archived utility (nway/model.py `utilities`), `cand[z]` the people who may be given z, `adj` the ZIP adjacency M1 is judged on,
`base[i]` the ZIPs person i already owns in the channel (decided before the bargaining: they connect a winner's ZIPs and are never moved).

M1 (the territory is one piece) is kept as "the pieces of a person never go up": a move is taken only if the person's territory (base + won) has
no more pieces than before, or one piece when it had none.  A person whose base is already in several pieces keeps those and gains no new one.
td/audit.py judges the result afterwards on the whole channel; this file's rule is what the search keeps, not the verdict.

Four answers, in this order:
  1. relaxation: the LP max t s.t. g_i - d_i >= t (ZIPs split, no contiguity).  t below -LP_TOL (the LP's own accuracy) proves the reserves cannot all be
     met: INFEASIBLE, nothing is built.
  2. few enough assignments (<= ENUM_LIMIT): all of them, the best by the objective among those with every g_i > d_i (strictly, no margin) whose territories pass
     the M1 rule: OPTIMAL (exact).  When none has every g_i > d_i: INFEASIBLE if the best allocation's smallest g_i - d_i is below -ENUM_TOL (proved: every allocation was
     tried), NUMERICALLY UNCERTAIN if it is within ENUM_TOL of 0 (a tie the floats cannot settle; nothing is shipped).
  3. otherwise a seeded growth along the adjacency from the bases, then single-ZIP moves while the objective rises: LOCAL (a local optimum of single
     moves, NO optimality proof; the note says so), or NOT FOUND when the relaxation can meet the reserves but the search did not, or NUMERICALLY UNCERTAIN
     when the relaxation's own slack is within LP_TOL of 0.
DELTA is for the search's smoothing only: the objective below a gap of DELTA is extended linearly (slope 1/DELTA), so the search starts from an allocation that breaks a
reserve and still climbs out of it.  It never decides feasibility: an allocation is feasible only when every g_i - d_i > 0 (strictly), in the dollars of the input.
"""
import math
import random

import numpy as np
from scipy.optimize import linprog

DELTA = 1e-9          # on the scaled values (largest u = 1): the search's smoothing of log, never a reserve margin
LP_TOL = 1e-7         # the LP's own accuracy (HiGHS primal feasibility), on the scaled values: a relaxation slack below -LP_TOL proves the reserves cannot be met
ENUM_TOL = 1e-12      # float noise of an exhaustive comparison on the scaled values: a best slack below -ENUM_TOL is proved negative
UNCERTAIN = "NUMERICALLY UNCERTAIN"
LOCAL_NOTE = "LOCAL: no optimality proof"
ENUM_LIMIT = 200_000
MAX_M1_CHECKS = 200_000
GAIN_TOL = 1e-12
RESTARTS = 8           # random-seeded restarts after the first growth (random.Random(0): a rerun is the same)


def phi(x):
    """log x for x >= DELTA, its tangent line below (concave, so the climb works from an allocation that breaks a reserve)."""
    x = np.asarray(x, float)
    return np.where(x >= DELTA, np.log(np.maximum(x, DELTA)), math.log(DELTA) + (x - DELTA) / DELTA)


def value(g, d):
    return float(phi(np.asarray(g) - np.asarray(d)).sum())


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
    """The best common slack t of g_i - d_i over fractional assignments (no contiguity).  U, d scaled; C[i, z] who may take z."""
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
    return float(-res.fun)


# ------------------------------------------------------------------ all assignments
def enumerate_best(U, C, d, nodes, adj, pieces):
    """(owner, feasible or the best smallest slack, m1) of the best of every assignment: the best by the objective among those with every g_i > d_i whose territories keep the
    M1 rule; if every such assignment breaks the rule, the one with fewest pieces above it (the best objective among them) is returned with m1 False;
    none with every g_i > d_i: (None, best smallest slack, True)."""
    n, K = U.shape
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
    good = np.flatnonzero((slack > 0).all(1))            # strictly g > d: no margin
    if not len(good):
        return None, float(slack.min(1).max()), True
    V = phi(slack[good]).sum(1)
    order = good[np.argsort(-V, kind="stable")]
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
    candidate with none), while the M1 rule holds for both; repeated until no move raises it by more than GAIN_TOL (and the float noise of the terms).  `own` {z: i} is changed in place."""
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
            best, bj = -math.inf, None
            for j in np.flatnonzero(C[:, k]):
                if j == i or not (n_have[j] == 0 or any(full.get(w) == j for w in adj.get(z, ()))):
                    continue
                terms = (phi(g[j] + U[j, k] - d[j]).item(), phi(g[i] - U[i, k] - d[i]).item(), phi(g[j] - d[j]).item(), phi(g[i] - d[i]).item())
                gain = terms[0] + terms[1] - terms[2] - terms[3]
                if gain > best and gain > GAIN_TOL + 1e-12 * max(map(abs, terms)):      # the terms are ~1e10 below a broken reserve: float noise is not a gain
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
def solve(U, cand, d, nodes, adj, base):
    """Result for one state and channel.  U (people x nodes) and d (people) in dollars of utility, cand (people x nodes) booleans, nodes the contested ZIPs,
    adj {zip: neighbours}, base [set of ZIPs each person already owns in the channel, outside `nodes`]."""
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
    t = relaxation(Us, C, ds)
    if t < -LP_TOL:
        return Result(None, "INFEASIBLE", t=t * scale, note="the reserves cannot all be met even when ZIPs are split")
    pieces = Pieces(adj, base)
    if math.prod(int(c) for c in C.sum(0)) <= ENUM_LIMIT:
        own, feas, m1 = enumerate_best(Us, C, ds, nodes, adj, pieces)
        if own is None:
            if feas < -ENUM_TOL:
                return Result(None, "INFEASIBLE", t=t * scale, note="no allocation of the ZIPs meets every reserve (the ZIPs do not split)")
            return Result(None, UNCERTAIN, t=t * scale, note="the best allocation is within float noise of a reserve: g > d cannot be settled")
        g = _gains(U, nodes, own)
        if not (g > d).all():                                  # the scaled comparison and the dollars disagree: a tie, not a proof
            return Result(None, UNCERTAIN, t=t * scale, note="the best allocation is within float noise of a reserve: g > d cannot be settled")
        return Result(own, "OPTIMAL", g=g, feasible=True, m1=m1, t=t * scale)
    base_owner = {z: i for i, zs in enumerate(base) for z in zs}
    rng = random.Random(0)
    best = None
    for start in range(1 + RESTARTS):                          # the growth, then seeded restarts, the best objective wins
        own = ascent(Us, C, ds, nodes, adj, pieces, base_owner, grow(C, Us, nodes, adj, base_owner, None if start == 0 else rng))
        v = value(_gains(Us, nodes, own), ds)
        if best is None or v > best[0] + GAIN_TOL:
            best = (v, own)
    own = best[1]
    g = _gains(U, nodes, own)
    feas = bool((g > d).all())                                 # strictly, in the dollars of the input
    won = [{z for z, i in own.items() if i == p} for p in range(n)]
    status, note = ("LOCAL", LOCAL_NOTE) if feas else (UNCERTAIN, "the relaxation's slack is within its accuracy of 0 and the search found nothing: g > d cannot be settled") \
        if t <= LP_TOL else ("NOT FOUND", "the relaxation meets the reserves, the search did not find an allocation that does")
    return Result(own if feas else None, status, g=g, feasible=feas, m1=m1_rule(pieces, won), t=t * scale, note=note)


def _gains(U, nodes, own):
    g = np.zeros(U.shape[0])
    for k, z in enumerate(nodes):
        g[own[z]] += U[own[z], k]
    return g
