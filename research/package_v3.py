"""Build the versioned V3 submission using the independently verified V2 inventory."""
from hashlib import sha256
from pathlib import Path, PurePosixPath
from shutil import copy2
from zipfile import ZipFile

from package_submission import SECRET_FILE, verify_text, write_zip

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS = ROOT.parent / "Final_Submission_2026_V2"
FINAL = ROOT.parent / "Final_Submission_2026_V3"
PACKETS = ROOT.parent / "Review_Packets_2026_V3"
ARCHIVE = ROOT.parent / "AdaptiveGen-Reproducibility-2026-V3.zip"
SOURCE_EXTRA = {
    "docs/V3_REVIEW_AND_EVALUATION.md",
    "research/audit_v3.py",
    "research/build_presentation_v3_body.mjs",
    "research/package_v3.py",
    "research/v3-report-template.md",
    "scripts/classroom-rehearsal.mjs",
}


def build_source():
    archived = PREVIOUS / "03_Source_Code/adaptivegen-source.zip"
    with ZipFile(archived) as original:
        paths = {PurePosixPath(name).relative_to("adaptive-learning").as_posix()
                 for name in original.namelist() if not name.endswith("/")}
    output = FINAL / "03_Source_Code/adaptivegen-source.zip"
    output.parent.mkdir(parents=True, exist_ok=True)
    records = []
    for name in sorted(paths | SOURCE_EXTRA):
        relative = PurePosixPath(name)
        path = ROOT.joinpath(*relative.parts)
        assert not path.is_symlink() and ".." not in relative.parts
        assert not any(SECRET_FILE.search(part) for part in relative.parts)
        verify_text(path)
        records.append((path, "adaptive-learning/" + name))
    write_zip(output, records)
    return output


def main():
    FINAL.mkdir(exist_ok=True)
    for line in (PREVIOUS / "MANIFEST_SHA256.txt").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        source = PREVIOUS / name
        assert sha256(source.read_bytes()).hexdigest() == digest, name
        directory = PurePosixPath(name).parts[0]
        if (directory in {"04_Dataset", "05_Model", "06_Experiments", "08_Demo", "10_Viva"}
                or name.startswith("02_Presentation/campus-assets/")):
            if name.startswith("04_Dataset/reviewer-packets/"):
                continue
            dest = FINAL / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                copy2(source, dest)

    packets = FINAL / "04_Dataset/reviewer-packets"
    packets.mkdir(exist_ok=True)
    for file in sorted(PACKETS.iterdir()):
        if file.name in {"README.md", "assignments.csv", "Calibration.md", "Coordinator-Overlap.md"} or (
                file.suffix == ".html" and file.stem.endswith(("-primary", "-secondary"))):
            copy2(file, packets / file.name)
    build_source()
    required = ("01_Report/AdaptiveGen-V3.docx", "01_Report/AdaptiveGen-V3.pdf",
                "02_Presentation/AdaptiveGen-V3.pptx", "02_Presentation/AdaptiveGen-V3.pdf",
                "02_Presentation/Three-Speaker-Guide.md", "08_Demo/Classroom-fallback.mp4",
                "09_Reproducibility/Reproduction.md", "11_Verification/VERIFICATION_REPORT.md",
                "README.md", "SUBMISSION_CHECKLIST.md")
    for name in required:
        assert (FINAL / name).is_file(), name
    manifest = FINAL / "MANIFEST_SHA256.txt"
    items = sorted(path for path in FINAL.rglob("*") if path.is_file() and path != manifest)
    hashes = []
    for path in items:
        assert not path.is_symlink() and not SECRET_FILE.search(path.name) and not path.name.startswith(("~", "mso"))
        if path.suffix != ".mp4":
            verify_text(path)
        hashes.append(f"{sha256(path.read_bytes()).hexdigest()}  {path.relative_to(FINAL).as_posix()}")
    manifest.write_text("\n".join(hashes) + "\n", encoding="utf-8", newline="\n")
    write_zip(ARCHIVE, [(path, f"{FINAL.name}/{path.relative_to(FINAL).as_posix()}") for path in [*items, manifest]])
    print(f"{len(items)} files. Archive SHA-256 {sha256(ARCHIVE.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
