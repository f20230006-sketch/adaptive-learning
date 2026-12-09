"""Inter-annotator agreement on double-labelled rows (docs/DATASET_GUIDE.md section 6 step 4).

Usage:  python dataset/scripts/agreement.py [--a krish] [--b karishma]
        python dataset/scripts/agreement.py --second yuvraj   # one person did the whole blind sheet:
                                                              # their labels vs whoever reviewed each row

Compares two HUMAN annotators on every row both labelled. Reports:
  pass/fail at 0.75: Cohen's kappa        (target >= 0.7)
  5-level score: quadratic weighted kappa (target >= 0.7) and MAE
  misconception sets: mean Jaccard        (target >= 0.7)
Without --a/--b it picks the two human annotators with the most shared rows.
"""

import argparse
import itertools
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import catalog  # noqa: E402

MACHINE = {"llm_prelabel"}


def cohen_kappa(a, b, categories, weights=None):
    n = len(a)
    if n == 0:
        return float("nan")
    k = len(categories)
    pos = {c: i for i, c in enumerate(categories)}
    observed = [[0.0] * k for _ in range(k)]
    for x, y in zip(a, b):
        observed[pos[x]][pos[y]] += 1
    row = [sum(observed[i]) for i in range(k)]
    col = [sum(observed[i][j] for i in range(k)) for j in range(k)]
    if weights is None:
        weights = [[0.0 if i == j else 1.0 for j in range(k)] for i in range(k)]
    num = sum(weights[i][j] * observed[i][j] for i in range(k) for j in range(k))
    den = sum(weights[i][j] * row[i] * col[j] / n for i in range(k) for j in range(k))
    return 1.0 if den == 0 else 1 - num / den


def jaccard(x, y):
    x, y = set(x), set(y)
    return 1.0 if not x and not y else len(x & y) / len(x | y)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--a")
    parser.add_argument("--b")
    parser.add_argument("--second", help="blind annotator, compared with the other human on each row")
    arguments = parser.parse_args()

    rows = [row for _, row, _ in catalog.read_answers() if row is not None]
    probe_path = os.path.join(catalog.DATASET_DIR, "team_v1", "length-probe-v1.jsonl")
    rows += [row for _, row, _ in catalog.read_answers(probe_path) if row is not None]
    pairs = {}
    for row in rows:
        humans = {l["annotator"]: l for l in row.get("labels", []) if l["annotator"] not in MACHINE}
        for a, b in itertools.combinations(sorted(humans), 2):
            pairs.setdefault((a, b), []).append((humans[a], humans[b], row))
    if arguments.second:
        key = ("first reviewers", arguments.second)
        pairs[key] = []
        for row in rows:
            humans = {l["annotator"]: l for l in row.get("labels", []) if l["annotator"] not in MACHINE}
            others = sorted(name for name in humans if name != arguments.second)
            if arguments.second in humans and others:
                pairs[key].append((humans[others[0]], humans[arguments.second], row))
    elif arguments.a and arguments.b:
        key = tuple(sorted((arguments.a, arguments.b)))
    elif pairs:
        key = max(pairs, key=lambda k: len(pairs[k]))
    else:
        print("no rows are labelled by two human annotators yet")
        return 1
    shared = pairs.get(key, [])
    print("annotators %s vs %s: %d shared rows" % (key[0], key[1], len(shared)))
    if not shared:
        return 1

    sa = [x["correctness"] for x, _, _ in shared]
    sb = [y["correctness"] for _, y, _ in shared]
    pf_a = [s >= 0.75 for s in sa]
    pf_b = [s >= 0.75 for s in sb]
    anchors = list(catalog.ANCHORS)
    quad = [[((i - j) / (len(anchors) - 1)) ** 2 for j in range(len(anchors))] for i in range(len(anchors))]

    kappa_pf = cohen_kappa(pf_a, pf_b, [False, True])
    kappa_w = cohen_kappa(sa, sb, anchors, quad)
    mae = sum(abs(x - y) for x, y in zip(sa, sb)) / len(sa)
    jac = sum(jaccard(x["misconceptions"], y["misconceptions"]) for x, y, _ in shared) / len(shared)

    def flag(value, target=0.7):
        return "ok" if value >= target else "BELOW TARGET"

    print("  pass/fail Cohen kappa      %.3f  %s" % (kappa_pf, flag(kappa_pf)))
    print("  5-level weighted kappa     %.3f  %s" % (kappa_w, flag(kappa_w)))
    print("  score MAE                  %.3f" % mae)
    print("  misconception Jaccard      %.3f  %s" % (jac, flag(jac)))
    disagree = [r["answer_id"] for x, y, r in shared
                if x["correctness"] != y["correctness"] or set(x["misconceptions"]) != set(y["misconceptions"])]
    print("  %d rows disagree (adjudicate these): %s" % (len(disagree), ", ".join(disagree)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
