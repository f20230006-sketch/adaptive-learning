# Presentation I promise traceability

| Promise | Source | Verification and result | Scope |
|---|---|---|---|
| ML skill graph and question bank | `CatalogService`, `questions.json`, `questions-expanded-v1.json` | 15 skills, 33 historical and 63 expanded questions | Items are authored rubrics |
| Open-ended assessment | `ChatCompletionsModelGateway` | Rehearsal recorded scores 0.50 and 1.00 | Human-grade accuracy remains open |
| Learner skill estimate | `AssessmentService`, `AssessmentController` | Running mean, uncertainty and relogin/restart state checked | Unobserved ability is unmeasured |
| Adaptive follow-up | `DiagnosticSelection`, `HybridBenchmarkTest` | Frozen hybrid recall 66.9%, expanded development 65.9% | Stationary simulations |
| Misconception feedback | Rubric catalogue and controlled label validator | V3 probe F1 for original Qwen 0.667 | Authored probes and 12 cases |
| Personalized teaching | `InterventionType` and `UnifiedTeachingProbeTest` | Four real responses, two classroom feedback modes | Expert relevance and leakage adjudication pending |
| Baselines and learning gain | `research/summarize_v2.py`, pilot protocol | Random and fixed baseline comparisons, sensitivity assumption reported | Empirical gain needs participants and consent |
| Supervised adaptation | `model/`, archived adapter traces and unified export guard | Three historical runs documented | No eligible approved references for a new run |
| Teacher/student interface and demo | `frontend/src/App.tsx`, `scripts/unified-demo.ps1` | Browser screenshots and two-account restart | Classroom rehearsed locally |
