"""Assemble the V4 evidence from a V3-verified source inventory and explicit additions."""
import argparse
from hashlib import sha256
import os
from pathlib import Path, PurePosixPath
from shutil import copy2
from zipfile import ZipFile

from package_submission import SECRET_FILE, verify_text, write_zip

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline_source", type=Path)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    dest = args.evidence.resolve()
    if dest.name != "AdaptiveGen_V4_Research" or args.archive.resolve().parent != dest.parent:
        raise ValueError("Use the distinct V4 folder and archive")
    if args.archive.name != "AdaptiveGen-V4-Research.zip":
        raise ValueError("Use the dedicated V4 archive name")
    with ZipFile(args.baseline_source) as base:
        original = {PurePosixPath(n).relative_to("adaptive-learning").as_posix(): base.read(n)
                    for n in base.namelist() if not n.endswith("/")}
    changed = [name for name, body in original.items() if (ROOT / name).read_bytes() != body]
    if changed != ["docs/AGENT_HANDOFF.md"]:
        raise ValueError(f"Unexpected baseline edits: {changed}")
    extras = {"docs/V4_ANNOTATION_PROTOCOL.md", "research/build_v4_brief.mjs", "research/format_v4_addendum.py",
              "research/package_v4.py", "tests/test_gemini_annotation.py"}
    extras.update(p.relative_to(ROOT).as_posix() for p in (ROOT / "dataset/gemini").iterdir()
                  if p.is_file() and p.suffix in {".py", ".json", ".txt", ".html"})
    store = dest / "03_Source_Code/adaptivegen-source.zip"
    store.parent.mkdir(exist_ok=True)
    keys = [os.environ[name].encode() for name in ("GEMINI_API_KEY","OPENAI_API_KEY") if os.environ.get(name)]
    entries = []
    for name in sorted(original.keys() | extras):
        file = ROOT / name
        check(file, keys)
        entries.append((file, "adaptive-learning/" + name))
    write_zip(store, entries)
    dataset = dest / "04_Dataset"
    dataset.mkdir(exist_ok=True)
    for name in ("answers.jsonl", "splits.json", "DATASET_CARD.md"):
        copy2(ROOT / "dataset" / name, dataset / name)
    required = (
        "academic/AdaptiveGen-V4-addendum.docx", "academic/AdaptiveGen-V4-addendum.pdf",
        "academic/AdaptiveGen-V4-research-brief.pptx", "academic/AdaptiveGen-V4-research-brief.pdf",
        "raw/flash-lite/events.jsonl", "derived/pilot-summary.json", "derived/silver-labels.jsonl",
        "derived/disagreements.json", "derived/review-queue.json", "verification/Verification.md",
        "Annotation-Protocol.md", "README.md",
    )
    for name in required:
        if not (dest / name).is_file():
            raise FileNotFoundError(name)
    manifest = dest / "MANIFEST_SHA256.txt"
    files = sorted(p for p in dest.rglob("*") if p.is_file() and p != manifest)
    hashes = []
    for file in files:
        check(file, keys)
        hashes.append(f"{sha256(file.read_bytes()).hexdigest()}  {file.relative_to(dest).as_posix()}")
    manifest.write_text("\n".join(hashes) + "\n", encoding="utf-8", newline="\n")
    write_zip(args.archive, [(p, f"{dest.name}/{p.relative_to(dest).as_posix()}") for p in [*files, manifest]])
    print(f"V4 package: {len(files)} files; SHA-256 {sha256(args.archive.read_bytes()).hexdigest()}")


def check(path, keys):
    if path.is_symlink() or SECRET_FILE.search(path.name) or path.name.startswith(("mso", "~")):
        raise ValueError(f"Unexpected path: {path.name}")
    if path.suffix not in {".zip", ".docx", ".pptx", ".pdf"}:
        data = path.read_bytes()
        if any(key in data for key in keys):
            raise ValueError(f"Supplied credential leaked to {path.name}")
    verify_text(path)


if __name__ == "__main__":
    main()
