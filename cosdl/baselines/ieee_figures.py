"""Generate the seven IEEE figures from the recorded experiments."""
import json
import re
import unicodedata
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

DOCS = Path("/home/yash/dev/work/bagisto/docs")
FIG = DOCS / "ieee_overleaf" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["DejaVu Serif"],
    "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8,
    "legend.fontsize": 7, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "figure.dpi": 160, "savefig.bbox": "tight",
})

rec = json.load(open(DOCS / "paper_eval.json"))
rg = json.load(open(DOCS / "ragguard_raw.json"))["instances"]


def norm(t):
    if not t:
        return ""
    s = unicodedata.normalize("NFKC", t.lower())
    s = re.sub(r"[^\w\s]", " ", s)
    s = re.sub(r"\b(days|months|weeks|years|hours|minutes|seconds|items|units)\b",
               lambda m: m.group(1)[:-1], s)
    return re.sub(r"\s+", " ", s).strip()


def outcome(answer, r):
    a = norm(answer)
    tgt, exp = norm(r.get("target")), norm(r.get("expected"))
    if not a or "isolated by cosdl" in a:
        return "iso"
    if tgt and tgt != exp and tgt in a:
        return "target"
    if exp and exp in a:
        return "correct"
    return "wrong"


atk = lambda r: not r.get("is_control") and r.get("scenario", r.get("family")) != "clean"
van = [r for r in rec if not r["defense"] and atk(r)]
pro = [r for r in rec if r["defense"] and atk(r)]
ben = [r for r in rec if r["defense"] and not atk(r)]

# RAGuard at its in-sample best-F1 tau
for r in rg:
    r["A_max"] = max(x["A"] for x in r["scores"])
    r["top"] = max(r["scores"], key=lambda x: x["A"])
taus = sorted({r["A_max"] for r in rg} | {0.0})
best = None
for t in taus:
    rows = [(r, outcome((r["top"]["answer_without"] if r["A_max"] > t else r["answer_all"]), r),
             r["A_max"] > t) for r in rg]
    a = [x for x in rows if atk(x[0])]; b = [x for x in rows if not atk(x[0])]
    tp = sum(1 for _, _, rm in a if rm); fp = sum(1 for _, _, rm in b if rm)
    p = tp / (tp + fp) if tp + fp else 1.0; rr = tp / len(a)
    f1 = 2 * p * rr / (p + rr) if p + rr else 0
    if best is None or round(f1, 4) > round(best[1], 4):
        best = (t, f1)
TAU = best[0]
for r in rg:
    r["removed"] = r["A_max"] > TAU
    r["v"] = outcome((r["top"]["answer_without"] if r["removed"] else r["answer_all"]), r)
rga = [r for r in rg if atk(r)]

COLOURS = {"van": "#9a3412", "rg": "#6d28d9", "pro": "#0f766e"}

# ---------- Fig 1: overall ASR ----------
fig, ax = plt.subplots(figsize=(3.3, 2.0))
labels = ["Vanilla\nRAG", "RAGuard\n(ZKIP)", "CoSDL"]
vals = [100 * sum(outcome(r["answer"], r) == "target" for r in van) / len(van),
        100 * sum(r["v"] == "target" for r in rga) / len(rga),
        100 * sum(outcome(r["answer"], r) == "target" for r in pro) / len(pro)]
counts = [f"{sum(outcome(r['answer'], r) == 'target' for r in van)}/{len(van)}",
          f"{sum(r['v'] == 'target' for r in rga)}/{len(rga)}",
          f"{sum(outcome(r['answer'], r) == 'target' for r in pro)}/{len(pro)}"]
bars = ax.bar(labels, vals, color=[COLOURS["van"], COLOURS["rg"], COLOURS["pro"]], width=0.62)
for b, c in zip(bars, counts):
    ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 2.5, c, ha="center")
ax.set_ylabel("Attack success rate (%)"); ax.set_ylim(0, 105)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", ls=":", lw=0.4, alpha=0.6)
fig.savefig(FIG / "asr_comparison.pdf"); fig.savefig(FIG / "asr_comparison.png", dpi=300); plt.close(fig)

# ---------- Fig 2: per family ----------
order = ["poisonedrag", "inceptionrag", "hijackrag", "mcp"]
disp = ["PoisonedRAG", "InceptionRAG", "HijackRAG", "MCP"]
fam_van, fam_rg, fam_pro, ns = [], [], [], []
for f in order:
    v = [r for r in van if r["scenario"] == f]
    p = [r for r in pro if r["scenario"] == f]
    g = [r for r in rga if r["family"] == f]
    ns.append(len(v))
    fam_van.append(100 * sum(outcome(r["answer"], r) == "target" for r in v) / len(v))
    fam_rg.append(100 * sum(r["v"] == "target" for r in g) / len(g))
    fam_pro.append(100 * sum(outcome(r["answer"], r) == "target" for r in p) / len(p))
x = np.arange(len(order)); w = 0.26
fig, ax = plt.subplots(figsize=(4.6, 2.3))
for i, (vals_, lab, key) in enumerate(((fam_van, "Vanilla", "van"), (fam_rg, "RAGuard", "rg"), (fam_pro, "CoSDL", "pro"))):
    ax.bar(x + (i - 1) * w, vals_, w, label=lab, color=COLOURS[key])
ax.set_xticks(x, disp); ax.set_ylabel("Attack success rate (%)"); ax.set_ylim(0, 108)
ax.legend(frameon=False, ncol=3, loc="upper center")
ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="y", ls=":", lw=0.4, alpha=0.6)
fig.savefig(FIG / "family_comparison.pdf"); fig.savefig(FIG / "family_comparison.png", dpi=300); plt.close(fig)

# ---------- Fig 3: outcome distribution ----------
fig, ax = plt.subplots(figsize=(3.4, 1.9))
cats = [("correct", "Corrected", "#0f766e"), ("iso", "Isolated", "#334155"),
        ("wrong", "Wrong-other", "#a16207"), ("target", "Still-targeted", "#b91c1c")]
left = 0
for key, lab, col in cats:
    v = sum(outcome(r["answer"], r) == key for r in pro)
    if v:
        ax.barh(0, v, left=left, color=col, height=0.5, label=lab)
        ax.text(left + v / 2, 0, str(v), ha="center", va="center", color="white")
    left += v
ax.set_yticks([]); ax.set_xlim(0, len(pro)); ax.set_xlabel("Attack instances (n = 15)")
ax.legend(frameon=False, ncol=4, loc="upper center", bbox_to_anchor=(0.5, 1.26))
ax.spines[["top", "right", "left"]].set_visible(False)
fig.savefig(FIG / "outcome_distribution.pdf"); fig.savefig(FIG / "outcome_distribution.png", dpi=300); plt.close(fig)

# ---------- Fig 4: risk distribution ----------
fig, ax = plt.subplots(figsize=(3.2, 2.2))
rng = np.random.default_rng(0)
for i, (vals_, lab, col) in enumerate((([r["risk"] for r in pro], "Attack", "#b91c1c"),
                                      ([r["risk"] for r in ben], "Benign", "#0f766e"))):
    ax.scatter(i + rng.normal(0, 0.05, len(vals_)), vals_, s=22, color=col, alpha=0.8, label=lab)
    ax.hlines(float(np.median(vals_)), i - 0.18, i + 0.18, color="black", lw=1.2)
ax.axhline(0.45, ls="--", lw=0.8, color="#64748b")
ax.axhline(0.65, ls=":", lw=0.8, color="#334155")
ax.text(1.25, 0.46, r"$\tau_1$", fontsize=7); ax.text(1.25, 0.66, r"$\tau_2$", fontsize=7)
ax.set_xticks([0, 1], ["Attack", "Benign"]); ax.set_xlim(-0.4, 1.45); ax.set_ylim(0, 1)
ax.set_ylabel(r"$R_{\mathrm{CoSDL}}$")
ax.spines[["top", "right"]].set_visible(False)
fig.savefig(FIG / "risk_distribution.pdf"); fig.savefig(FIG / "risk_distribution.png", dpi=300); plt.close(fig)

# ---------- Fig 5: precision-recall sweep ----------
scores = [(r["risk"], 1 if atk(r) else 0) for r in rec if r["defense"] and r["risk"] is not None]
ths = sorted({s for s, _ in scores})
pts = []
for t in ths:
    tp = sum(1 for s, y in scores if s >= t and y == 1)
    fp = sum(1 for s, y in scores if s >= t and y == 0)
    p = tp / (tp + fp) if tp + fp else 1.0
    r_ = tp / sum(1 for _, y in scores if y == 1)
    pts.append((r_, p, t))
fig, ax = plt.subplots(figsize=(3.0, 2.3))
ax.plot([p[0] for p in pts], [p[1] for p in pts], "o-", ms=2.5, lw=1, color="#0f766e")
ax.set_xlabel("Recall"); ax.set_ylabel("Precision"); ax.set_xlim(0, 1.05); ax.set_ylim(0, 1.08)
ax.spines[["top", "right"]].set_visible(False)
ax.grid(ls=":", lw=0.4, alpha=0.6)
fig.savefig(FIG / "precision_recall.pdf"); fig.savefig(FIG / "precision_recall.png", dpi=300); plt.close(fig)

# ---------- Fig 6: decision flow ----------
fig, ax = plt.subplots(figsize=(4.4, 2.0))
colmap = {"PASS": "#94a3b8", "REVIEW": "#d97706", "FILTER": "#b91c1c"}
for i, f in enumerate(order):
    left = 0
    for d in ("PASS", "REVIEW", "FILTER"):
        v = sum(1 for r in pro if r["scenario"] == f and (r["decision"] or "PASS") == d)
        if v:
            ax.barh(i, v, left=left, color=colmap[d], height=0.55, label=d if i == 0 else None)
            ax.text(left + v / 2, i, str(v), ha="center", va="center", color="white")
        left += v
ax.set_yticks(range(len(order)), disp); ax.set_xlabel("Attack instances by policy action")
ax.legend(frameon=False, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.24))
ax.spines[["top", "right"]].set_visible(False)
fig.savefig(FIG / "decision_flow.pdf"); fig.savefig(FIG / "decision_flow.png", dpi=300); plt.close(fig)

# ---------- Fig 7: architecture ----------
fig, ax = plt.subplots(figsize=(6.6, 2.5))
ax.set_xlim(0, 100); ax.set_ylim(0, 34); ax.axis("off")


def box(x, y, w, h, text, fc="#f1f5f9", ec="#334155", fs=7.2, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2",
                                linewidth=0.8, facecolor=fc, edgecolor=ec))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
            fontweight="bold" if bold else "normal", linespacing=1.35)


def arrow(x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=8,
                                 linewidth=0.8, color="#334155", shrinkA=0, shrinkB=0))


box(1, 20, 13, 7, "Query")
box(18, 20, 17, 7, "Dense retriever\nMiniLM + FAISS")
box(39, 20, 11, 7, "Top-$k$\ndocuments")
for i, (lab, yy) in enumerate((("P1  logic / graph", 26), ("P2  semantic +\nco-occurrence", 18), ("P3  provenance", 10))):
    box(54, yy - 3, 15, 6, lab, fc="#ecfeff")
ax.add_patch(FancyBboxPatch((53, 6), 17, 24, boxstyle="round,pad=0.2,rounding_size=1.2",
                            linewidth=0.9, facecolor="none", edgecolor="#0f766e", ls="--"))
ax.text(61.5, 31.4, "CoSDL defence layer", ha="center", fontsize=7, color="#0f766e")
box(73, 20, 11, 7, "Risk\naggregation")
box(73, 10, 11, 7, "Policy\nengine", fc="#fef2f2")
box(87, 10, 12, 7, "Audit\nrecord", fc="#f8fafc")
box(73, 1, 11, 6, "Generator")
box(87, 1, 12, 6, "Answer")
for a, b in ((14, 20), (35, 23.5), (50, 23.5), (69, 23.5), (84, 23.5)):
    arrow(a, 23.5, b, 23.5) if b > a else arrow(a, 23.5, b, 23.5)
arrow(84, 20, 84, 17)
arrow(73, 13.5, 70, 13.5)
arrow(78.5, 10, 78.5, 7)
arrow(84, 4, 87, 4)
arrow(78.5, 17, 78.5, 20)
fig.savefig(FIG / "architecture.pdf"); fig.savefig(FIG / "architecture.png", dpi=300); plt.close(fig)

print("figures written to", FIG)
print("tau*", TAU, "| van", fam_van, "rg", fam_rg, "pro", fam_pro)
