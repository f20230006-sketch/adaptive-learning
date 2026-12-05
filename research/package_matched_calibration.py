"""Assemble the matched calibration research supplement without touching earlier releases."""
import argparse
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
from shutil import copy2
from zipfile import ZipFile

from package_submission import SECRET_FILE, verify_text, write_zip

ROOT = Path(__file__).resolve().parents[1]
RELEASE = "AdaptiveGen_V4_Matched_Calibration"
EDITABLE_BASE = {"docs/AGENT_HANDOFF.md", "dataset/gemini/local_teacher_pilot.py",
                 "backend/src/test/java/com/adaptivelearning/assessment/GroundedGraderProbeTest.java"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("baseline_source", type=Path)
    p.add_argument("release", type=Path)
    p.add_argument("archive", type=Path)
    a = p.parse_args()
    release = a.release.resolve()
    if release.name != RELEASE or a.archive.resolve() != release.parent / "AdaptiveGen-V4-Matched-Calibration.zip":
        raise ValueError("Use the dedicated matched calibration output paths")
    with ZipFile(a.baseline_source) as base:
        originals = {PurePosixPath(n).relative_to("adaptive-learning").as_posix(): base.read(n)
                     for n in base.namelist() if not n.endswith("/")}
    changed = {name for name, body in originals.items() if (ROOT / name).read_bytes() != body}
    if changed - EDITABLE_BASE:
        raise ValueError(f"Unexpected baseline edits: {changed}")
    new = {"docs/V4_MATCHED_CALIBRATION.md", "research/package_matched_calibration.py",
           "tests/test_matched_calibration.py"}
    new.update(p.relative_to(ROOT).as_posix() for p in (ROOT / "dataset/gemini").iterdir()
               if p.is_file() and p.suffix in {".py", ".json"})
    credentials = [os.environ[n].encode() for n in ("OPENAI_API_KEY", "GEMINI_API_KEY") if os.environ.get(n)]

    def check(f):
        if f.is_symlink() or SECRET_FILE.search(f.name):
            raise ValueError(f"Unexpected archive input: {f.name}")
        if f.suffix != ".zip" and any(secret in f.read_bytes() for secret in credentials):
            raise ValueError(f"Credential detected: {f.name}")
        verify_text(f)

    source = release / "03_Source_Code/adaptivegen-source.zip"
    source.parent.mkdir(exist_ok=True)
    for name in originals.keys() | new:
        check(ROOT / name)
    write_zip(source, [(ROOT / name, "adaptive-learning/" + name) for name in sorted(originals.keys() | new)])
    dataset = release / "04_Dataset"
    dataset.mkdir(exist_ok=True)
    for origin in (ROOT / "dataset/answers.jsonl", ROOT / "dataset/splits.json",
                   ROOT / "dataset/gemini/new_question_pilot.json"):
        copy2(origin, dataset / origin.name)
    for name in ("Calibration-Report.md", "Calibration-Protocol.md", "raw/qwen-original.jsonl",
                 "derived/matched-summary.json", "derived/local-pilot-audit.json",
                 "derived/coordinator-review-queue.json", "paired-blind/human-status.json"):
        if not (release / name).is_file():
            raise FileNotFoundError(name)
    manifest = release / "MANIFEST_SHA256.txt"
    files = sorted(f for f in release.rglob("*") if f.is_file() and f != manifest)
    lines = []
    for f in files:
        check(f)
        lines.append(f"{sha256(f.read_bytes()).hexdigest()}  {f.relative_to(release).as_posix()}")
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    write_zip(a.archive, [(f, release.name + "/" + f.relative_to(release).as_posix()) for f in [*files, manifest]])
    print(f"{len(files)} verified inputs; archive SHA-256 {sha256(a.archive.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
