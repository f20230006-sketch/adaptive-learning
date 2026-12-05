# Completion checklist

## V2 completion status

| Phase | State | Evidence or dependency |
| --- | --- | --- |
| Adaptive application and evaluation | VERIFIED_COMPLETE | Hybrid and original paths, local real-model demo, two learner restarts, frozen 48,000-run simulator and matched baselines. |
| Exploratory grader and training | VERIFIED_COMPLETE | Actual inference, two initial LoRA ranks and a corrected teacher run. Original Qwen remains the default. |
| Human gold and held-out benchmark | HUMAN_INPUT_REQUIRED | Independent labels, overlap adjudication and freeze. |
| Teaching and learning | HUMAN_INPUT_REQUIRED | Expert review and consented learner pilot. |
| Hosted signed-in workflow | EXTERNAL_BLOCKER | Render timed out in the read-only V2 check. |
| Local V2 academic deliverables | VERIFIED_COMPLETE | Rendered Word and PowerPoint deliverables and PDFs in the separate V2 package. |

## V1 checklist retained for history

| Phase | State | Exit evidence or dependency |
| --- | --- | --- |
| A Workspace audit | VERIFIED_COMPLETE | Source, existing modifications, tools, deployment and dataset checked. |
| B Application | VERIFIED_COMPLETE | Server-side state, roles and real local model path. Public end-to-end verification tracked separately. |
| C Gateway safeguards | VERIFIED_COMPLETE | Type checks, parse recovery and regression tests. Semantic grading and hint quality require study. |
| D Dataset integrity | VERIFIED_COMPLETE | Dataset audit and hash, with three overlap candidates documented. |
| D Human labels and freeze | HUMAN_INPUT_REQUIRED | Annotate 441 rows, double-review 89, review overlap candidates, adjudicate and hash approved decisions. |
| E GPU smoke | VERIFIED_COMPLETE | Run metadata plus independently loaded adapter output. |
| E Main training | HUMAN_INPUT_REQUIRED | Approved train and development exports. |
| F Final grader benchmark | HUMAN_INPUT_REQUIRED | Approved held-out labels and hosted model access for that comparator. |
| G Selection benchmark | VERIFIED_COMPLETE | Historical and extended results, figures and explicit assumptions. |
| H Teaching evaluation | HUMAN_INPUT_REQUIRED | Run qualitative scoring with independent reviewers and inspect next-question leakage. |
| I Pilot | HUMAN_INPUT_REQUIRED | Instructor approval and participant permission. |
| J Model integration | VERIFIED_COMPLETE | OpenAI-compatible local gateway and adapter reload. Continue with base model for demo. |
| K Hosted signed-in workflow | EXTERNAL_BLOCKER | Public health and CORS are verified. Production model configuration and persistence after restart require separate operator evidence. |
| L Local QA | VERIFIED_COMPLETE | Browser workflow, two real-model API trajectories and H2 restart checks passed. |
| M Literature | VERIFIED_COMPLETE | Source records are linked in the report. |
| N Report | VERIFIED_COMPLETE | Editable source, DOCX and PDF. |
| O Presentation | VERIFIED_COMPLETE | BITS style deck, PDF, speaker guide and backup slides. |
| P Demonstration | VERIFIED_COMPLETE | Local service launch, two-persona rehearsal and recorded fallback evidence. |
| Q Viva | VERIFIED_COMPLETE | Evidence-linked defense guide. |
| R Reproduction package | VERIFIED_COMPLETE | Source and experiment archives, checksums and extraction test. |
| S Independent audit | VERIFIED_COMPLETE | Evidence and local artifact audit complete. Hosted signed-in and academic approval dependencies remain listed above. |
