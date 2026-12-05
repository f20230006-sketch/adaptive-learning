"""Generate the V2 paper figures from saved experimental results."""
import argparse
import json
from pathlib import Path
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

LABELS = {
    "original": "Original adaptive", "fixed": "Unrestricted fixed", "random": "Unrestricted random",
    "strict_fixed": "Strict fixed", "strict_random": "Strict random", "hybrid": "Hybrid",
    "diagnostic_fixed": "Diagnostic fixed", "diagnostic_random": "Diagnostic random",
    "no_probes": "Hybrid without probes", "no_followup": "Hybrid without early follow-up",
}
COLORS = {"hybrid": "#243c73", "original": "#a33c2e", "diagnostic_fixed": "#25867a",
          "diagnostic_random": "#63832a", "strict_fixed": "#95632e", "strict_random": "#7a627b"}


def save(fig, destination):
    fig.savefig(destination, dpi=220, bbox_inches="tight")
    plt.close(fig)


def plot(summary, args):
    out = args.destination
    out.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    selection = summary["selection"]
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.4), layout="constrained")
    for key in ("original", "strict_fixed", "strict_random", "hybrid", "diagnostic_fixed", "diagnostic_random"):
        budgets = [6, 12, 18]
        rec = [selection["by_setting"][f"{b}/0.12/0.0"][key]["recall"] for b in budgets]
        axes[0].plot(budgets, rec, marker="o", color=COLORS[key], label=LABELS[key])
        noise = [0.0, .12, .25]
        errors = [selection["by_setting"][f"12/{x}/0.0"][key]["mae"] for x in noise]
        axes[1].plot(noise, errors, marker="o", color=COLORS[key])
    axes[0].set(xlabel="Question budget", ylabel="Gap recall", xticks=[6, 12, 18], ylim=(0, 1))
    axes[1].set(xlabel="Added score noise (SD)", ylabel="Skill MAE", xticks=[0, .12, .25])
    axes[0].legend(loc="upper left", fontsize=7.2, ncol=2, frameon=False)
    for ax in axes:
        ax.grid(axis="y", alpha=.22)
    save(fig, out / "coverage-noise.png")

    fig, ax = plt.subplots(figsize=(8, 3.5), layout="constrained")
    keys = ["original", "no_probes", "hybrid", "no_followup", "diagnostic_fixed", "diagnostic_random"]
    values = [selection["primary"][k]["recall"] for k in keys]
    bars = ax.barh([LABELS[k] for k in keys], values,
                   color=[COLORS.get(k, "#8796a6") for k in keys])
    ax.set(xlim=(0, 1), xlabel="Gap recall at budget 12 and added noise SD .12")
    ax.bar_label(bars, labels=[f"{v:.1%}" for v in values], padding=4)
    ax.invert_yaxis()
    save(fig, out / "ablations-v2.png")

    fig, axes = plt.subplots(1, 2, figsize=(9, 3.1), layout="constrained")
    series = [(args.rank8, "#243c73", "Initial rank 8"), (args.rank16, "#25867a", "Initial rank 16")]
    if args.recovery:
        series.append((args.recovery, "#a33c2e", "Corrected rank 8"))
    for src, color, label in series:
        data = json.loads(src.read_text(encoding="utf8"))
        hist = data["history"]
        for ax, key in zip(axes, ("loss", "eval_loss")):
            points = {r["step"]: r[key] for r in hist if key in r}
            if key == "eval_loss":
                points = {}
                for rec in hist:
                    if key in rec:
                        points.setdefault(rec["step"], rec[key])
            ax.semilogy(list(points), list(points.values()), "o-", color=color,
                        label=label)
            ax.set(xlabel="Optimizer update", ylabel="Token cross-entropy")
    axes[0].set_title("Training windows")
    axes[1].set_title("Provisional development set")
    axes[1].legend(frameon=False)
    save(fig, out / "lora-learning-curves.png")

    if summary["grading"]:
        fig, ax = plt.subplots(figsize=(8.5, 3.25), layout="constrained")
        items = list(summary["grading"].items())
        labels = [k.replace("Qwen/Qwen3-1.7B/", "Base / ").replace("adaptivegen-v2-r8/", "LoRA r8 / ")
                  for k, _ in items]
        ax.barh(labels, [d.get("accepted", 0) for _, d in items], color="#243c73", label="Accepted after retry")
        ax.scatter([d.get("bare_json_first", 0) for _, d in items], range(len(items)),
                   color="#f0a31e", label="First reply is bare JSON", zorder=3)
        ax.set(xlim=(0, 12.7), xlabel="Authored probes (12 per configuration)", xticks=range(0, 13, 2))
        ax.invert_yaxis()
        ax.legend(loc="lower right", fontsize=8, frameon=True)
        save(fig, out / "grader-probes.png")


def diagram(out, skills):
    nodes = json.loads(skills.read_text(encoding="utf8"))["skills"]
    prefix = """digraph G { graph [rankdir=TB,dpi=210, bgcolor="white", nodesep=0.16, ranksep=0.42];
    node [shape=box,style="rounded,filled",color="#94a8c8",fillcolor="#eff4ff",fontname="Arial",fontsize=15];
    edge [color="#526989",arrowsize=.65];"""
    lines = [prefix]
    for s in nodes:
        label = s["name"].replace(" and ", " and\\n").replace("Fundamentals", "\\nFundamentals")
        lines.append(f'"{s["id"]}" [label="{label}"];')
        lines.extend(f'"{p}" -> "{s["id"]}";' for p in s["prerequisites"])
    lines.append("}")
    path = out / "skill-graph.dot"
    path.write_text("\n".join(lines), encoding="utf-8")
    subprocess.run(["dot", "-Tpng", str(path), "-o", str(out / "skill-graph.png")], check=True)
    flow = """digraph G {
      graph [rankdir=TB,dpi=220,bgcolor="white",nodesep=.23,ranksep=.29];
      node [shape=box,style="rounded,filled",fillcolor="#ecf2fc",color="#93a7c8",fontname="Arial",fontsize=16];
      edge [fontname="Arial",fontsize=12,color="#455d86"];
      state [label="Persisted skill estimates\\nand session history"];
      follow [label="One early eligible follow-up\\nfor a blocking weakness"];
      eligible [label="First observation on\\nan eligible skill"];
      probe [label="One diagnostic probe\\non an unassessed blocked skill",fillcolor="#fff2d8"];
      practice [label="Eligible practice on\\nweakest observed skill"];
      stop [label="End session and retain\\nmastery for next practice"];
      state -> follow; follow -> eligible [label="else"]; eligible -> probe [label="else"];
      probe -> practice [label="else"]; practice -> stop [label="no item"];
    }"""
    p = out / "hybrid-policy.dot"
    p.write_text(flow, encoding="utf-8")
    subprocess.run(["dot", "-Tpng", str(p), "-o", str(out / "hybrid-policy.png")], check=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("summary", type=Path)
    parser.add_argument("rank8", type=Path)
    parser.add_argument("rank16", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--skills", type=Path, default=Path("backend/src/main/resources/data/skills.json"))
    parser.add_argument("--recovery", type=Path)
    args = parser.parse_args()
    plot(json.loads(args.summary.read_text(encoding="utf8")), args)
    diagram(args.destination, args.skills)
