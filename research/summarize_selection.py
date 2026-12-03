"""Aggregate the production-selector benchmark and regenerate its figures."""
import argparse
import csv
from collections import defaultdict
import json
from pathlib import Path
from statistics import mean, stdev

FIELDS = ("asked", "covered", "first_detection_penalized", "prerequisite_violations",
          "mae", "rmse", "elapsed_ns")


def ratio(a, b):
    return a / b if b else None


def summarize(rows):
    tp, fp, fn = (sum(int(row[key]) for row in rows) for key in ("tp", "fp", "fn"))
    return {
        "trials": len(rows), "true_gaps": tp + fn, "tp": tp, "fp": fp, "fn": fn,
        "recall": ratio(tp, tp + fn), "precision": ratio(tp, tp + fp),
        "f1": ratio(2 * tp, 2 * tp + fp + fn),
        **{key: mean(float(row[key]) for row in rows) for key in FIELDS},
    }


def aggregate(rows, keys):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[key] for key in keys)].append(row)
    return [{**dict(zip(keys, key)), **summarize(group)} for key, group in sorted(groups.items())]


def plot(result, dataset, destination):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    palette = dict(adaptive="#24497C", fixed="#B7681F", random="#478279")
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.7), layout="constrained")
    for policy, color in palette.items():
        for ax, field, ylabel, fixed_field, fixed_value, x_key in [
            (axes[0], "recall", "Gap recall", "noise", "0.0", "budget"),
            (axes[1], "mae", "Mean skill-estimation error", "budget", "12", "noise"),
        ]:
            data = [row for row in result if row["policy"] == policy and row[fixed_field] == fixed_value]
            data.sort(key=lambda row: float(row[x_key]))
            ax.errorbar([float(row[x_key]) for row in data], [row[field] for row in data],
                        yerr=[row[f"{field}_seed_sd"] for row in data],
                        marker="o", color=color, label=policy.title(), capsize=3)
            ax.set(xlabel="Question budget" if x_key == "budget" else "Added score noise (SD)",
                   ylabel=ylabel)
            ax.grid(axis="y", alpha=.2)
    axes[0].set(ylim=(0, 1), xticks=[6, 12, 18])
    axes[1].set(xticks=[0, .12, .25])
    axes[0].legend(frameon=False)
    fig.savefig(destination / "selection.png", dpi=220)
    plt.close(fig)

    fig, axes = plt.subplots(1, 2, figsize=(10, 3.3), layout="constrained")
    for ax, label, values in [
        (axes[0], "Dataset split", dataset["split"]),
        (axes[1], "Answer provenance", {k: v for k, v in dataset["source"].items() if v}),
    ]:
        names = list(values)
        bars = ax.barh([name.replace("_", " ") for name in names], [values[name] for name in names],
                       color="#24497C")
        ax.bar_label(bars, padding=4)
        ax.set(xlim=(0, max(values.values()) * 1.15), xlabel="Answers", title=label)
        ax.invert_yaxis()
    fig.savefig(destination / "dataset.png", dpi=220)
    plt.close(fig)

    selected = [row for row in result if row["budget"] == "12" and row["noise"] == "0.12"]
    selected = [row for row in selected if row["policy"] not in {"fixed", "random"}]
    fig, ax = plt.subplots(figsize=(7, 3.25), layout="constrained")
    names = [row["policy"].replace("_", " ") for row in selected]
    bars = ax.barh(names, [row["recall"] for row in selected], color="#24497C")
    ax.bar_label(bars, labels=[f"{row['recall']:.1%}" for row in selected], padding=5)
    ax.set(xlim=(0, 1), xlabel="Gap recall", title="Selection ablations at budget 12")
    ax.invert_yaxis()
    fig.savefig(destination / "ablations.png", dpi=220)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("raw", type=Path)
    parser.add_argument("dataset_audit", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--figures", type=Path)
    args = parser.parse_args()
    with args.raw.open() as stream:
        rows = list(csv.DictReader(stream))
    keys = ("policy", "budget", "noise")
    summary = aggregate(rows, keys)
    seed_groups = aggregate(rows, (*keys, "seed"))
    for group in summary:
        values = [row for row in seed_groups if all(row[k] == group[k] for k in keys)]
        for field in ("recall", "mae"):
            group[f"{field}_seed_sd"] = stdev(row[field] for row in values)
    output = {"trial_count": len(rows), "groups": summary,
              "by_profile": aggregate(rows, (*keys, "profile")), "by_seed": seed_groups}
    args.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    if args.figures:
        args.figures.mkdir(parents=True, exist_ok=True)
        plot(summary, json.loads(args.dataset_audit.read_text()), args.figures)


if __name__ == "__main__":
    main()
