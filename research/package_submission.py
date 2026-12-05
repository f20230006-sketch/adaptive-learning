"""Assemble a credential-free, hash-verified AdaptiveGen submission."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from shutil import copy2
import subprocess
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
RUN = ROOT / ".experiment-runs"
SECRETS = re.compile(
    rb"sk-(?:proj-)?[A-Za-z0-9_-]{28,}|gsk_[A-Za-z0-9]{32,}|"
    rb"(?:ghp_|github_pat_|hf_)[A-Za-z0-9_]{28,}|"
    rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"
)
ALLOWED_TOP = {"backend", "frontend", "dataset", "model", "research", "scripts", "tests", "docs"}
ALLOWED_ROOT = {".env.example", ".gitignore", "README.md", "AGENTS.md"}
SECRET_FILE = re.compile(r"(^\.env(?!\.example$)|\.pem$|\.key$|^credentials(?:\.|$))", re.I)


def verify_text(file):
    if file.suffix in {".png", ".jpg", ".pdf", ".docx", ".pptx", ".zip", ".safetensors"}:
        return
    if SECRETS.search(file.read_bytes()):
        raise ValueError(f"Potential secret in {file.name}; inspect locally before distributing")


def write_zip(path, entries):
    with ZipFile(path, "w", ZIP_DEFLATED, compresslevel=7) as archive:
        for file, name in entries:
            archive.write(file, name)
    with ZipFile(path) as archive:
        corrupted = archive.testzip()
        if corrupted:
            raise ValueError(f"Failed CRC in {corrupted}")


def copy_from(source, target, required=True):
    if not source.is_file():
        if required:
            raise FileNotFoundError(source)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    copy2(source, target)
    verify_text(target)


def source_entries():
    raw = subprocess.check_output(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"], cwd=ROOT)
    for name in sorted(set(raw.decode("utf-8").split("\0")) - {""}):
        relative = Path(name)
        file = ROOT / relative
        if not (relative.parts[0] in ALLOWED_TOP or name in ALLOWED_ROOT) or not file.is_file():
            continue
        if file.is_symlink() or any(SECRET_FILE.search(part) for part in relative.parts):
            raise ValueError(f"Unexpected source inventory item {name}")
        verify_text(file)
        yield file, f"adaptive-learning/{relative.as_posix()}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    dest = args.destination.resolve()
    dest.mkdir(parents=True, exist_ok=True)
    if WORKSPACE.resolve() not in dest.parents:
        raise ValueError("Submission destination must be inside the workspace")
    (dest / "03_Source_Code").mkdir(exist_ok=True)
    write_zip(dest / "03_Source_Code/adaptivegen-source.zip", source_entries())
    files = {
        "04_Dataset/answers.jsonl": ROOT / "dataset/answers.jsonl",
        "04_Dataset/splits.json": ROOT / "dataset/splits.json",
        "04_Dataset/DATASET_GUIDE.md": ROOT / "docs/DATASET_GUIDE.md",
        "04_Dataset/rubric_issues.md": ROOT / "dataset/rubric_issues.md",
        "04_Dataset/Dataset-Card.md": ROOT / "dataset/DATASET_CARD.md",
        "04_Dataset/dataset-audit.json": RUN / "dataset-audit.json",
        "04_Dataset/annotation-status.json": RUN / "agreement-status.json",
        "05_Model/model-card.md": ROOT / "model/MODEL_CARD.md",
        "05_Model/requirements.txt": ROOT / "model/requirements.txt",
        "05_Model/smoke-fixtures.json": ROOT / "model/provisional_smoke.json",
        "05_Model/run.json": RUN / "qwen-smoke-clean/run.json",
        "05_Model/train.log": RUN / "qwen-train.log",
        "05_Model/train-export.jsonl": RUN / "qwen-smoke-clean/train.jsonl",
        "05_Model/dev-export.jsonl": RUN / "qwen-smoke-clean/dev.jsonl",
        "05_Model/checkpoint-4-trainer-state.json": RUN / "qwen-smoke-clean/checkpoints/checkpoint-4/trainer_state.json",
        "06_Experiments/EXPERIMENT_PROTOCOL.md": ROOT / "docs/EXPERIMENT_PROTOCOL.md",
        "06_Experiments/selection-extended.csv": ROOT / "backend/target/selection-extended.csv",
        "06_Experiments/selection-summary.json": RUN / "selection-summary.json",
        "06_Experiments/qwen-base-predictions.jsonl": RUN / "qwen-base-predictions.jsonl",
        "06_Experiments/qwen-lora-predictions.jsonl": RUN / "qwen-lora-predictions.jsonl",
        "06_Experiments/teaching-review.csv": ROOT / "research/teaching_review.csv",
        "06_Experiments/pilot-template.csv": ROOT / "research/pilot_template.csv",
        "06_Experiments/PILOT_PROTOCOL.md": ROOT / "docs/PILOT_PROTOCOL.md",
        "11_Verification/VERIFICATION_REPORT.md": ROOT / "docs/VERIFICATION_REPORT.md",
        "11_Verification/PROJECT_STATUS.md": ROOT / "docs/PROJECT_STATUS.md",
        "11_Verification/COMPLETION_CHECKLIST.md": ROOT / "docs/COMPLETION_CHECKLIST.md",
        "11_Verification/AGENT_HANDOFF.md": ROOT / "docs/AGENT_HANDOFF.md",
        "11_Verification/final-verify.log": RUN / "final-verify.log",
    }
    for catalog_name in ("skills.json", "questions.json", "misconceptions.json"):
        files[f"04_Dataset/rubrics-v1/{catalog_name}"] = ROOT / "backend/src/main/resources/data" / catalog_name
    for name in ("adapter_config.json", "adapter_model.safetensors", "README.md"):
        files[f"05_Model/provisional-adapter/{name}"] = RUN / "qwen-smoke-clean/adapter" / name
    for path in (WORKSPACE / "Review_Packets_2026").iterdir():
        if path.suffix in {".html", ".csv", ".md"} and (
                path.name in {"README.md", "assignments.csv"}
                or path.stem in {f"{name}-{role}" for name in ("yuvaraj", "krish", "karishma")
                                 for role in ("primary", "secondary")}):
            files[f"04_Dataset/reviewer-packets/{path.name}"] = path
    for name in ("bits-campus-header.jpg", "bits-header-mark.png"):
        files[f"02_Presentation/campus-assets/{name}"] = WORKSPACE / "presentations/template" / name
    for name in ("ablations.png", "dataset.png", "selection.png", "architecture.png", "training.png"):
        if (RUN / "figures" / name).is_file():
            files[f"07_Figures/{name}"] = RUN / "figures" / name

    optional = {
        "08_Demo/demo-run.json": RUN / "demo-final.json",
        "08_Demo/restart-verification.json": RUN / "demo-restart.json",
        "08_Demo/browser-verification.json": RUN / "browser-passed/verification.json",
        "08_Demo/dashboard.png": RUN / "browser-passed/dashboard.png",
        "08_Demo/feedback.png": RUN / "browser-passed/feedback.png",
        "08_Demo/mobile-dashboard.png": RUN / "browser-passed/mobile-dashboard.png",
        "11_Verification/frontend.log": RUN / "frontend-verify.log",
        "11_Verification/python.log": RUN / "python-verify.log",
        "11_Verification/deployment.json": RUN / "deployment.json",
        "11_Verification/slides-validation.json": RUN / "slides-verified/validation.json",
        "11_Verification/security-scan.json": RUN / "security-scan.json",
        "06_Experiments/provisional-robustness.jsonl": RUN / "provisional-robustness.jsonl",
        "06_Experiments/provisional-lexical.json": RUN / "provisional-lexical.json",
    }
    for name, source in files.items():
        copy_from(source, dest / name)
    for name, source in optional.items():
        copy_from(source, dest / name, False)

    expected = (
        "01_Report/AdaptiveGen-Report.md", "01_Report/AdaptiveGen-Report.docx", "01_Report/AdaptiveGen-Report.pdf",
        "02_Presentation/AdaptiveGen-Final.pptx", "02_Presentation/AdaptiveGen-Final.pdf",
        "02_Presentation/Three-Speaker-Guide.md", "08_Demo/Demo-Runbook.md",
        "09_Reproducibility/Reproduction.md", "10_Viva/AdaptiveGen-Viva.md",
    )
    for name in expected:
        if not (dest / name).is_file():
            raise FileNotFoundError(dest / name)

    manifest = dest / "MANIFEST_SHA256.txt"
    entries = sorted(item for item in dest.rglob("*") if item.is_file() and item != manifest)
    records = []
    for item in entries:
        verify_text(item)
        name = item.relative_to(dest).as_posix()
        if item.is_symlink() or any(SECRET_FILE.search(part) for part in Path(name).parts):
            raise ValueError(f"Unexpected final deliverable {name}")
        records.append(f"{sha256(item.read_bytes()).hexdigest()}  {name}")
    manifest.write_text("\n".join(records) + "\n", encoding="utf-8", newline="\n")
    if args.archive:
        archive = args.archive.resolve()
        if dest == archive or dest in archive.parents:
            raise ValueError("Place reproduction ZIP outside the submission folder")
        write_zip(archive, ((item, f"{dest.name}/{item.relative_to(dest).as_posix()}")
                            for item in [*entries, manifest]))
        print(json.dumps({"files": len(entries), "archive_bytes": archive.stat().st_size,
                          "archive_sha256": sha256(archive.read_bytes()).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
