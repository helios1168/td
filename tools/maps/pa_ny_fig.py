"""PA, NY and NJ (#154): each person's $ against target, and NJ's open $, from a run's masked CSVs. Usage: pa_ny_fig.py <run folder> <out.png>"""
import csv, sys, collections as C
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams["text.parse_math"] = False
D, OUT = sys.argv[1], sys.argv[2]; SC, E = "CA1_R105R", "CRBG"
load = {r["HOLDER"]: float(r["ASSIGNED_USD"]) / 1e9 for r in csv.DictReader(open(D + "/gap_load.csv", encoding="utf-8-sig")) if SC in r["SCENARIO"].split() and r["EST_SOURCE"] == E}
src = {r["HOLDER"]: r["SOURCE"] for r in csv.DictReader(open(D + "/gap_person.csv", encoding="utf-8-sig")) if SC in r["SCENARIO"].split() and r["EST_SOURCE"] == E}
nj = C.Counter(); pa_wh = 0.0
for r in csv.DictReader(open(D + "/gap_cell.csv", encoding="utf-8-sig")):
    if SC not in r["SCENARIO"].split() or r["EST_SOURCE"] != E: continue
    v = float(r["MM_OPP"]) / 1e9
    if r["STATE"] == "NJ" and r["CHANNEL"] == "OPEN": nj["national firms" if r["NEW_DIST"] in ("NATIONAL (CHASE)", "WELLS FI", "WELLS WH") else "banks"] += v
    if r["STATE"] == "PA" and r["NEW_DIST"] in ("WH",): pa_wh += v
N, R, W, P, G, O = "#5C2D91", "#00A3AD", "#E8743B", "#1F1446", "#B0B0B0", "#C8102E"
rows = [("R11", "national", "NY", N, 1.25), ("R113", "national", "NY", N, 1.25), ("R95", "national", "PA", N, 1.25),
        ("R41", "regional", "NY", R, 1.25), ("R161", "regional", "NY", R, 1.25), ("R128", "regional", "PA", R, 1.25),
        ("R131", "WH", "NY", W, 1.0), ("R68", "WH", "NJ", W, 1.0)]
fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.4), gridspec_kw={"width_ratios": [2.4, 1]})
for i, (k, role, st, c, tgt) in enumerate(rows):
    v = load[k]; a.bar(i, v, color=c, width=.7)
    a.text(i, v + .04, f"${v:.2f}B", ha="center", fontsize=10, color=c, weight="bold")
    a.plot([i - .4, i + .4], [tgt, tgt], color=P, ls="--", lw=1)
    a.add_patch(plt.Rectangle((i - .4, tgt * .85), .8, tgt * .3, color=G, alpha=.25, lw=0))
a.annotate(f"after the WH plan: ${load['R128'] - pa_wh:.2f}B\n(PA wirehouses ${pa_wh:.2f}B move to WH)", (5, load["R128"] - pa_wh), (5.6, 2.45), fontsize=9, color=R,
           arrowprops=dict(arrowstyle="->", color=R, lw=.8))
a.plot([4.6, 5.4], [load["R128"] - pa_wh] * 2, color=P, lw=2.5, zorder=5)
a.set_xticks(range(len(rows))); a.set_xticklabels([f"{k} ({src.get(k, '')})\n{role}, {st}" for k, role, st, *_ in rows], fontsize=9)
a.set_ylabel("$B assigned"); a.set_ylim(0, 2.75)
a.set_title("Each person's $ today, against target (dashed; grey band ±15%)", loc="left", fontsize=12, color=P)
for s in ("top", "right"): a.spines[s].set_visible(False)
y = 0
for lab, c in (("national firms", N), ("banks", R)):
    v = nj[lab]; b.bar(0, v, bottom=y, color=c, width=.5, edgecolor="white"); b.text(0, y + v / 2, f"{lab}\n${v:.2f}B", ha="center", va="center", color="white", fontsize=10); y += v
b.text(0, y + .05, f"${y:.2f}B open", ha="center", fontsize=11, color=O, weight="bold")
b.set_xlim(-.8, .8); b.set_ylim(0, 2.75); b.set_xticks([]); b.set_title("NJ: open (no national, no regional)", loc="left", fontsize=12, color=P)
for s in ("top", "right", "bottom"): b.spines[s].set_visible(False)
fig.text(.01, .01, "CRBG estimate, no fixed annuity, scenario CA1_R105R, owner's run 2026-12-08. $ assigned = gap_load ASSIGNED_USD (a shared state is split between its assignees).", fontsize=8.5, color="#555")
fig.tight_layout(rect=(0, .03, 1, 1)); fig.savefig(OUT, dpi=130); print(OUT)
