# AdaptiveGen

AdaptiveGen is a BITS Pilani Dubai Campus Generative AI course project. It grades short machine-learning answers against a rubric, updates a learner's skill estimate, and selects a follow-up. The React/TypeScript interface talks to a Spring Boot API. The API authenticates users, validates the model's output, and commits learner state and attempt history together. The question catalogue and prerequisite graph are versioned JSON resources. H2 supports a local demonstration, and hosted persistence requires configured PostgreSQL.

## Run the classroom profile

Install JDK 17, Maven, Node 24 with npm, and Python 3.13. Local Qwen inference also requires the CUDA/PyTorch environment and the pinned model in the Hugging Face cache. See the [model card](model/MODEL_CARD.md) and [model architecture](docs/MODEL_ARCHITECTURE.md). Install the model dependencies in a dedicated environment and cache the pinned base model before rehearsing. No GPU or model is needed for CI.

From the repository root, start the cached model in one PowerShell terminal.

```powershell
python model/qwen_grader.py serve --port 18746
```

Start the API in another terminal.

```powershell
$env:MODEL_API_URL = 'http://127.0.0.1:18746/v1/chat/completions'
$env:MODEL_NAME = 'Qwen/Qwen3-1.7B'
$env:CATALOG_VERSION = 'expanded-v1'
$env:ASSESSMENT_POLICY = 'hybrid'
$env:MODEL_ASSESSMENT_STYLE = 'original'
$env:MASTERY_UPDATE_POLICY = 'mean'
$env:TEACHING_POLICY = 'process'
./scripts/start-local-backend.ps1
```

The script uses file-backed H2 and binds the API to loopback. No API key is required for this local service. See the [environment example](.env.example). In a third terminal run:

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev -- --host 127.0.0.1 --strictPort
```

Open the local frontend on port 5173. Browser requests under /api proxy to port 8080. The authenticated flow is POST /api/assessment/start, POST /api/assessment/answer and GET /api/student/attempts.

## Verify and reproduce

```powershell
mvn -B -f backend/pom.xml verify
npm --prefix frontend ci
npm --prefix frontend run lint
npm --prefix frontend run build
python -m pip install pytest==8.3.5
python -m pytest -q
python dataset/scripts/validate_dataset.py
python dataset/scripts/unified_dataset.py unified-dataset-audit.json
```

[Independent CI](.github/workflows/ci.yml) runs these deterministic checks. Its backend summary lists skipped opt-in tests. Actual model inference and GPU training are opt-in. The benchmark commands below regenerate results only when needed. Use separate output files for each configuration.

```powershell
mvn -B -f backend/pom.xml "-DhybridBenchmark=final" verify
mvn -B -f backend/pom.xml "-DhybridBenchmark=dev" "-DhybridCatalog=expanded-v1" verify
python research/summarize_v2.py backend/target/hybrid-expanded-v1-dev.csv expanded-dev-summary.json
```

The frozen bank has 33 questions and the classroom bank 63, across 15 skills and 38 controlled misconception identifiers. The frozen corpus holds 441 candidate answers. The separate length condition adds 20. See the [feature matrix](docs/TEAM_FEATURE_MATRIX.md) and [private intake procedure](docs/RELEASE_REVIEW_INTAKE.md). The review plan covers 196 unique answers across 250 assignments. Human-edited text and synthetic annotations are distinct from independently approved grades.

The classroom runs original Qwen with static process guidance. Prompt-v2, confidence-aware updating, generated teaching and the exploratory LoRA adapters remain experimental. Independent grading accuracy, confidence calibration, teaching quality and learner gains are unverified. See the [integration decision record](docs/INTEGRATION_DECISIONS.md), [deployment and rollback runbook](docs/DEPLOYMENT_RELEASE_RUNBOOK.md) and [proposed contribution statement](docs/CONTRIBUTION_FOR_APPROVAL.md). The team must confirm individual attribution.
