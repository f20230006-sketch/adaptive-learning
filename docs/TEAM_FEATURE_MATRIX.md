# Unified feature matrix

| Feature | Source and route | Evidence | Open dependency |
|---|---|---|---|
| Machine Learning question bank | `CatalogService`, `data/questions-expanded-v1.json` | Catalogue tests and six numerical checks | Review wording and level with teaching staff |
| Written-answer grading | `ChatCompletionsModelGateway`, `AssessmentService` | Schema tests, real local Qwen | Independent reference scores |
| Confidence | `AnswerEvaluation`, `MODEL_ASSESSMENT_STYLE=prompt-v2` | Real 0.90-confidence erroneous case, range and optional-field tests | Calibrate on matched blind references |
| Distinct teaching modes | `InterventionType`, `MODEL_TEACHING_STYLE=typed` | Four actual returned outputs, four service routes | Expert accuracy, relevance and solution disclosure ratings |
| Learner explanation | `AssessmentController`, `frontend/src/App.tsx` | UI shows score receipt and next-question reason, browser evidence | Inspect wording with learners |
| Adaptation and mastery | `DiagnosticSelection`, `HybridBenchmarkTest` | 480 historical final profiles and 288 expanded development profiles per condition | Human learner evaluation |
| Reviewer workflow | `dataset/scripts/unified_review.py` | 250 blind decisions across 196 cases in three versioned HTML packets | Returned independent assessments |
| Grader evaluation | `eval/run_grader.py`, `eval/metrics.py`, V4 score tools | Offline planning, archived traces, length-probe strata | Approved grades and permission for any hosted calls |
| Session persistence | Assessment repository and `scripts/unified-demo.ps1` | Two accounts recovered after backend restart | Authenticated hosted persistence |
| Deployment | Existing Render and Cloudflare configuration | Frontend 200 on 3 December, backend health unverified | Hosted model, revision and database checks |
