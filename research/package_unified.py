"""Create the versioned unified team archive from verified local release artifacts."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess

from package_submission import ALLOWED_TOP, ROOT, WORKSPACE, SECRET_FILE, copy_from, source_entries, verify_text, write_zip

V3 = WORKSPACE / "Final_Submission_2026_V3"
V4 = WORKSPACE / "AdaptiveGen_V4_Matched_Calibration"
RECOVERY = WORKSPACE / "AdaptiveGen_Unified_Recovery"
REVIEWS = WORKSPACE / "AdaptiveGen_Unified_Reviews"


def mirror(source, target):
    if not source.is_dir():
        raise FileNotFoundError(source)
    for item in sorted(source.rglob("*")):
        if item.is_file():
            copy_from(item, target / item.relative_to(source))


def package(destination, archive):
    if destination.parent != WORKSPACE or archive.parent != WORKSPACE or archive.exists():
        raise ValueError("Choose a new archive and a submission directory directly inside the workspace")
    ALLOWED_TOP.add("eval")
    write_zip(destination / "03_Source_Code/adaptivegen-source.zip", source_entries())
    for name in ("answers.jsonl", "splits.json", "prelabel_cache.jsonl", "DATASET_CARD.md"):
        copy_from(ROOT / "dataset" / name, destination / "04_Dataset" / name)
    for name in ("questions.json", "skills.json", "misconceptions.json", "questions-expanded-v1.json"):
        copy_from(ROOT / "backend/src/main/resources/data" / name, destination / "04_Dataset/catalogues" / name)
    mirror(ROOT / "dataset/team_v1", destination / "04_Dataset/team_v1")
    mirror(REVIEWS / "reviewer-packets", destination / "04_Dataset/reviewer-packets")
    for name in ("dataset-audit.json", "annotation-status.json", "cache-matched-audit.json"):
        copy_from(RECOVERY / name, destination / "04_Dataset" / name)
    copy_from(REVIEWS / "review-counts.json", destination / "04_Dataset/review-counts.json")
    mirror(V3 / "05_Model", destination / "05_Model/historical-v3")
    mirror(V3 / "06_Experiments", destination / "06_Experiments/historical-v3")
    for name in ("raw", "derived"):
        mirror(V4 / name, destination / "06_Experiments/v4-matched" / name)
    for name in ("Calibration-Protocol.md", "Calibration-Report.md"):
        copy_from(V4 / name, destination / "06_Experiments/v4-matched" / name)
    copy_from(V4 / "04_Dataset/new_question_pilot.json", destination / "06_Experiments/v4-matched/new_question_pilot.json")
    files = {
        "06_Experiments/hybrid-expanded-v1-dev.csv": ROOT / "backend/target/hybrid-expanded-v1-dev.csv",
        "06_Experiments/expanded-dev-summary.json": RECOVERY / "expanded-dev-summary.json",
        "06_Experiments/unified-teaching-probe.json": ROOT / "backend/target/unified-teaching-probe.json",
        "08_Demo/Classroom-fallback-V3.mp4": V3 / "08_Demo/Classroom-fallback.mp4",
        "08_Demo/unified-restart.json": RECOVERY / "unified-restart.json",
        "11_Verification/upstream-baseline-hashes.json": RECOVERY / "baseline-hashes.json",
        "11_Verification/presentation-validation.json": WORKSPACE / ".presentation-build/unified-approved/build/validation.json",
    }
    for name, path in files.items():
        copy_from(path, destination / name)
    mirror(RECOVERY / "unified-browser", destination / "08_Demo/unified-browser")
    mirror(V3 / "02_Presentation/campus-assets", destination / "02_Presentation/campus-assets")
    for name in ("unified-maven.log", "unified-frontend.log", "unified-python.log", "unified-teaching.log"):
        copy_from(RECOVERY / name, destination / "11_Verification" / name)
    for name in ("TEAM_INTEGRATION_AUDIT.md", "TEAM_FEATURE_MATRIX.md", "INTEGRATION_DECISIONS.md",
                 "FINAL_TASK_OWNERSHIP.md", "PRESENTATION_TRACEABILITY.md", "TEAM_HANDOFF_DRAFT.md",
                 "NUMERICAL_RUBRIC_REVIEW.md", "AGENT_HANDOFF.md"):
        copy_from(ROOT / "docs" / name, destination / "11_Verification" / name)
    for name in ("01_Report/AdaptiveGen-Unified.md", "01_Report/AdaptiveGen-Unified.docx",
                 "01_Report/AdaptiveGen-Unified.pdf", "02_Presentation/AdaptiveGen-Unified.pptx",
                 "02_Presentation/AdaptiveGen-Unified.pdf", "09_Reproducibility/Reproduction.md",
                 "10_Viva/AdaptiveGen-Viva.md"):
        if not (destination / name).is_file():
            raise FileNotFoundError(name)
    commits = subprocess.check_output(["git", "rev-list", "--parents", "-n", "1", "HEAD"], cwd=ROOT, text=True)
    (destination / "11_Verification/merge-revision.txt").write_text(commits, encoding="utf8")
    manifest = destination / "MANIFEST_SHA256.txt"
    entries = sorted(file for file in destination.rglob("*") if file.is_file() and file != manifest)
    records = []
    for file in entries:
        verify_text(file)
        local = file.relative_to(destination)
        if file.is_symlink() or any(SECRET_FILE.search(part) for part in local.parts):
            raise ValueError(f"Unexpected package path {local}")
        records.append(f"{sha256(file.read_bytes()).hexdigest()}  {local.as_posix()}")
    manifest.write_text("\n".join(records) + "\n", encoding="utf8", newline="\n")
    write_zip(archive, ((file, f"{destination.name}/{file.relative_to(destination).as_posix()}")
                       for file in [*entries, manifest]))
    print(json.dumps({"files":len(entries), "archive_bytes":archive.stat().st_size,
                      "archive_sha256":sha256(archive.read_bytes()).hexdigest()}, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    package(args.destination.resolve(), args.archive.resolve())
