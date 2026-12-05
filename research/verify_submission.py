"""Extract the local AdaptiveGen archive and verify its recorded SHA-256 digests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PurePosixPath
from zipfile import ZipFile


def unpack(source, destination):
    with ZipFile(source) as archive:
        if archive.testzip() is not None:
            raise ValueError(f"Corrupt zip member in {source.name}")
        names = archive.namelist()
        if len(names) != len(set(names)):
            raise ValueError(f"Duplicate path in {source.name}")
        for name in names:
            member = PurePosixPath(name)
            if member.is_absolute() or ".." in member.parts or "\\" in name or ":" in name:
                raise ValueError(f"Unexpected archive path in {source.name}")
        archive.extractall(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("new_directory", type=Path)
    args = parser.parse_args()
    dest = args.new_directory
    dest.mkdir(parents=True, exist_ok=False)
    unpack(args.archive, dest)
    manifests = list(dest.glob("*/MANIFEST_SHA256.txt"))
    if len(manifests) != 1:
        raise ValueError("Expected one root submission manifest")
    manifest = manifests[0]
    root = manifest.parent
    expected = dict((name, digest) for digest, name in
                    (line.split("  ", 1) for line in manifest.read_text(encoding="utf-8").splitlines()))
    actual = {item.relative_to(root).as_posix(): sha256(item.read_bytes()).hexdigest()
              for item in root.rglob("*") if item.is_file() and item != manifest}
    if actual != expected:
        raise ValueError("Archive contents do not match SHA-256 manifest")
    unpack(root / "03_Source_Code/adaptivegen-source.zip", dest / "source")
    source = dest / "source/adaptive-learning"
    for name in ("backend/pom.xml", "frontend/package-lock.json", "dataset/answers.jsonl", "model/qwen_grader.py"):
        if not (source / name).is_file():
            raise FileNotFoundError(source / name)
    if (source / "dataset/answers.jsonl").read_bytes() != (root / "04_Dataset/answers.jsonl").read_bytes():
        raise ValueError("Packaged dataset versions differ")
    print(json.dumps({"files_verified": len(actual), "archive_sha256": sha256(args.archive.read_bytes()).hexdigest(),
                      "extracted_source": str(source.resolve())}, indent=2))


if __name__ == "__main__":
    main()
