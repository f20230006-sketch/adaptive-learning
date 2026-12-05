"""Assemble V2 evidence in its own submission directory and hash every file."""
import argparse
from hashlib import sha256
from pathlib import Path

from package_submission import ROOT, RUN, WORKSPACE, copy_from, source_entries, verify_text, write_zip


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    dest = args.destination.resolve()
    archive = args.archive.resolve()
    if dest != WORKSPACE / "Final_Submission_2026_V2" or archive.parent != WORKSPACE:
        raise ValueError("Use the dedicated V2 workspace output paths")
    if archive.name != "AdaptiveGen-Reproducibility-2026-V2.zip":
        raise ValueError("Use the dedicated V2 reproducibility archive name")

    source_zip = dest / "03_Source_Code/adaptivegen-source.zip"
    source_zip.parent.mkdir(parents=True, exist_ok=True)
    write_zip(source_zip, source_entries())
    mappings = {
        "04_Dataset/answers.jsonl": ROOT / "dataset/answers.jsonl",
        "04_Dataset/splits.json": ROOT / "dataset/splits.json",
        "04_Dataset/Dataset-Card.md": ROOT / "dataset/DATASET_CARD.md",
        "04_Dataset/DATASET_GUIDE.md": ROOT / "docs/DATASET_GUIDE.md",
        "04_Dataset/dataset-audit.json": RUN / "v2-dataset-audit.json",
        "06_Experiments/iteration-2-protocol.md": ROOT / "docs/ITERATION_2_PROTOCOL.md",
        "06_Experiments/iteration-2-freeze.md": ROOT / "docs/ITERATION_2_FREEZE.md",
        "06_Experiments/hybrid-dev.csv": ROOT / "backend/target/hybrid-dev.csv",
        "06_Experiments/hybrid-final.csv": ROOT / "backend/target/hybrid-final.csv",
        "06_Experiments/historical-extended.csv": ROOT / "backend/target/selection-extended.csv",
        "06_Experiments/historical-selection.log": RUN / "v2-frozen-run.log",
        "06_Experiments/summary.json": RUN / "v2-complete-summary.json",
        "06_Experiments/grader-base-and-plain.jsonl": RUN / "v2-grader-clean-base.jsonl",
        "06_Experiments/grader-constrained.jsonl": ROOT / "backend/target/grader-v2-constrained.jsonl",
        "06_Experiments/grader-adapter-r8.jsonl": ROOT / "backend/target/grader-v2-adapter.jsonl",
        "06_Experiments/grader-adapter-counted.jsonl": ROOT / "backend/target/grader-v2-counted.jsonl",
        "06_Experiments/grader-lexical.jsonl": RUN / "v2-grader-lexical.jsonl",
        "06_Experiments/initial-loopback-trace.jsonl": ROOT / "backend/target/grader-v2-base.jsonl",
        "06_Experiments/probe-development-cases.json": ROOT / "research/grounded_probe_cases.json",
        "06_Experiments/teaching-review.csv": RUN / "v2-teaching-review.csv",
        "06_Experiments/pilot-protocol.md": ROOT / "docs/PILOT_PROTOCOL.md",
        "06_Experiments/pilot-template.csv": ROOT / "research/pilot_template.csv",
        "08_Demo/rehearsal.json": RUN / "v2-demo.json",
        "08_Demo/restart.json": RUN / "v2-restart.json",
        "08_Demo/browser-verification.json": RUN / "v2-browser/verification.json",
        "08_Demo/feedback.png": RUN / "v2-browser/feedback.png",
        "08_Demo/dashboard.png": RUN / "v2-browser/dashboard.png",
        "08_Demo/mobile.png": RUN / "v2-browser/mobile-dashboard.png",
        "11_Verification/maven.log": RUN / "v2-verification-final.log",
        "11_Verification/frontend.log": RUN / "v2-frontend.log",
        "11_Verification/dataset-and-python.log": RUN / "v2-dataset-and-python.log",
        "11_Verification/presentation-validation.json": RUN / "v2-slides/validation.json",
        "11_Verification/deployment.txt": RUN / "v2-deployment.txt",
        "11_Verification/schema-listener.json": RUN / "v2-schema-health.json",
        "11_Verification/independent-extraction.md": RUN / "v2-independent-audit.md",
        "11_Verification/AGENT_HANDOFF.md": ROOT / "docs/AGENT_HANDOFF.md",
        "05_Model/requirements.txt": ROOT / "model/requirements.txt",
    }
    for name in ("skills.json", "questions.json", "misconceptions.json"):
        mappings[f"04_Dataset/rubrics-v1/{name}"] = ROOT / "backend/src/main/resources/data" / name
    for name in ("teacher-raw.jsonl", "provisional-labels.jsonl", "teacher-run.json"):
        mappings[f"05_Model/{name}"] = RUN / "v2-teacher-clean" / name
        mappings[f"05_Model/counted-teacher/{name}"] = RUN / "v2-teacher-counted" / name
    mappings["05_Model/counted-rank8/run.json"] = RUN / "v2-lora-counted/run.json"
    mappings["05_Model/counted-rank8/training.log"] = RUN / "v2-lora-counted.log"
    for rank in (8, 16):
        mappings[f"05_Model/rank{rank}/run.json"] = RUN / f"v2-lora-r{rank}" / "run.json"
        mappings[f"05_Model/rank{rank}/training.log"] = RUN / f"v2-lora-r{rank}.log"
    for name in ("adapter_config.json", "adapter_model.safetensors"):
        mappings[f"05_Model/adapter/{name}"] = RUN / "v2-lora-r8/adapter" / name
        mappings[f"05_Model/rank16/adapter/{name}"] = RUN / "v2-lora-r16/adapter" / name
        mappings[f"05_Model/counted-adapter/{name}"] = RUN / "v2-lora-counted/adapter" / name
    for name in ("trainer_state.json", "optimizer.pt", "scheduler.pt", "rng_state.pth", "training_args.bin"):
        mappings[f"05_Model/checkpoint-42-state/{name}"] = RUN / "v2-lora-r8/checkpoints/checkpoint-42" / name
        mappings[f"05_Model/rank16/checkpoint-63-state/{name}"] = RUN / "v2-lora-r16/checkpoints/checkpoint-63" / name
        mappings[f"05_Model/checkpoint-47-state/{name}"] = RUN / "v2-lora-counted/checkpoints/checkpoint-47" / name
    for path in (WORKSPACE / "Review_Packets_2026_V2").iterdir():
        if path.name in {"README.md", "assignments.csv", "Calibration.md", "Coordinator-Overlap.md"}:
            mappings[f"04_Dataset/reviewer-packets/{path.name}"] = path
        elif path.suffix == ".html":
            mappings[f"04_Dataset/reviewer-packets/{path.name}"] = path
    for name in ("bits-campus-header.jpg", "bits-header-mark.png"):
        mappings[f"02_Presentation/campus-assets/{name}"] = WORKSPACE / "presentations/template" / name
    for name, location in mappings.items():
        copy_from(location, dest / name)
    for name in ("01_Report/AdaptiveGen-V2.md", "01_Report/AdaptiveGen-V2.docx", "01_Report/AdaptiveGen-V2.pdf",
                 "02_Presentation/AdaptiveGen-V2.pptx", "02_Presentation/AdaptiveGen-V2.pdf",
                 "02_Presentation/Three-Speaker-Guide.md", "08_Demo/Demo-Runbook.md",
                 "09_Reproducibility/Reproduction.md", "10_Viva/AdaptiveGen-Viva.md", "SUBMISSION_CHECKLIST.md"):
        if not (dest / name).is_file():
            raise FileNotFoundError(dest / name)
    manifest = dest / "MANIFEST_SHA256.txt"
    items = sorted(file for file in dest.rglob("*") if file.is_file() and file != manifest)
    hashes = []
    for file in items:
        verify_text(file)
        if file.is_symlink() or file.name in {".env", "restart.json"} and file.parent.name != "08_Demo":
            raise ValueError("Unexpected private file in submission")
        hashes.append(f"{sha256(file.read_bytes()).hexdigest()}  {file.relative_to(dest).as_posix()}")
    manifest.write_text("\n".join(hashes) + "\n", encoding="utf-8", newline="\n")
    write_zip(archive, ((file, f"{dest.name}/{file.relative_to(dest).as_posix()}") for file in [*items, manifest]))
    print(f"{len(items)} files. Zip SHA-256 {sha256(archive.read_bytes()).hexdigest()}")


if __name__ == "__main__":
    main()
