---
title: AdaptiveGen
subtitle: Diagnostic exploration and grounded assessment for machine learning fundamentals
author: Yuvaraj Nayak, Krish Khatri, and Karishma Doshi
date: 10 December 2026
lang: en
---

**BITS Pilani, Dubai Campus**  
Generative AI · Group P7 · S23  
Version 3 · Research audit 3 December 2026

# Abstract

AdaptiveGen estimates learner skills from short written responses and uses those estimates to select the next question. The initial selector stopped when prerequisites blocked every remaining item. We developed a diagnostic–remediation hybrid that permits a labelled probe for a blocked skill while applying the original prerequisite threshold to instruction. On 480 frozen synthetic profiles at budget 12 and added noise standard deviation 0.12, recall rose from 25.2% to 66.9% and the mean skill error fell from 0.208 to 0.143. Two matched policies with the same diagnostic permissions reached higher recall, exposing the cost of spending questions on remediation under stationary assumptions. The prototype also supports concept judgments with quote checks and deterministic scoring. Three Qwen3 LoRA runs used synthetic teacher data. The original Qwen grader is the release default. Human agreement, held-out scoring and learning gain remain unmeasured.

# 1. Research questions and contribution

**RQ1.** Can diagnostic exploration increase gap coverage without admitting prerequisite-blocked instructional items? **RQ2.** What does an immediate foundation follow-up cost relative to first-observation coverage? **RQ3.** How do decoding constraints, rubric decomposition and synthetic-supervision LoRA affect output validity and probe agreement? The engineering contribution is the combination of an auditable selector, evidence-bearing grades, and persistent feedback and reassessment. Skill graphs, adaptive testing and low-rank fine-tuning have established precedents.

# 2. Related work

Corbett and Anderson [1] model changing procedural knowledge as a latent state. Our running estimator provides a reproducible reference for sparse scores and has no inferred forgetting rate. Weiss [2] describes the role of item pools, termination rules and information in computerized adaptive testing. Our catalogue is hand authored, so the evaluated policy uses observed coverage as a proxy for collecting new information. Mohler et al. [3] establish a short-answer grading baseline based on semantic alignment. We use a transparent lexical rubric baseline and evaluate omission, unsupported attribution and abstention separately.

Hu et al. [4] describe low-rank adaptation of frozen models. The Qwen3 family supports non-thinking prompts suitable for short structured completions [5]. We use LM Format Enforcer to filter tokens under a JSON schema [6]. Geifman and El-Yaniv [7] motivate reporting accuracy alongside coverage when abstaining. Our rule-based rejection mechanism makes no statistical guarantee. Bastani et al. [8] separate assisted practice from unassisted testing in a field study. Its results motivate withholding solutions and reporting learner benefit only after a controlled pilot.

# 3. Application architecture

React and TypeScript present the current item, diagnosis and mastery. Spring Boot authenticates the session, selects an item, validates Qwen output, records a score and atomically advances the learner. The gateway accepts compatible hosted or local inference. It distinguishes transient provider HTTP failures from rejected output and does not write a grade on failure. The local demonstration uses file-backed H2. PostgreSQL remains the configured hosted database.

![Figure 1. AdaptiveGen architecture with the model boundary and transactional learner state.](../07_Figures/architecture.png){width=100%}

The 15-skill, 33-question catalogue includes 38 permitted misconception identifiers. Figure 2 shows skill prerequisites. Individual questions may declare additional prerequisite skills. A new session preserves lifetime scores and recent graded attempts. Insights displays up to 20 recent results, including their skill, score and time. An unfinished round can be resumed. After exhaustion a new practice round retains mastery and clears the per-round exclusion set.

![Figure 2. Complete machine learning skill graph. Edges point from prerequisite to dependent skill.](../07_Figures/skill-graph.png){width=100%}

# 4. Selection and estimation

For skill $s$ with $n$ previous observations and new grade $y$, the update is

$$
m_s'=\frac{n m_s+y}{n+1},\qquad u_s'=(n+2)^{-1/2}.\tag{1}
$$

An unassessed skill starts at $m_s=0.5$, $u_s=1$. The first grade replaces the initialization. The 0.60 gate controls instruction, and a measured estimate below 0.75 represents a detected gap. We exclude unassessed targets from positive gap calls. The legacy policy ranks eligible questions by

$$
2(1-m_s)+u_s+0.3\,\mathbf{1}[n=0]-0.2d.\tag{2}
$$

Here $d$ is authored item difficulty. The legacy policy first tries a distinct eligible item for a previously low-scored skill, then ranks all remaining eligible items. It stops when neither branch yields a question. Under a shared foundation the gate can block the entire tail, including unknown skills that are actually strong.

**Algorithm 1. Hybrid selection**

**1.** Consider only questions absent from this session’s answered IDs.  
**2.** Allow one early eligible follow-up on a newly observed skill below 0.60 when the weakness blocks an unanswered descendant.  
**3.** Otherwise ask the easiest eligible item on an unobserved skill.  
**4.** If no eligible first observation remains, allow one diagnostic item for each unassessed blocked target. Rank probes by the number of observed weak prerequisites, then by difficulty and stable ID. Record the selection as a diagnostic bypass and suppress tutor hints for that answer.  
**5.** After available first observations, offer eligible practice on the weakest estimate. Stop when no item remains. A new round can reuse items while retaining lifetime estimates.

![Figure 3. Priority order of the diagnostic–remediation selector.](../07_Figures/hybrid-policy.png){width=91%}

Novelty is an observable uncertainty proxy. The candidate does not infer topic equivalence across two questions with the same skill ID. Direct misconception links and exact phrase checks are recorded separately for expert review. Development compared the mean, new-score weight 0.5 after first assessment, and a Beta(1,1) fractional-evidence mean. At the main development setting, the Beta variant raised recall to 0.736 while increasing MAE to 0.224. Recency tied the selected mean at this setting. We retained the mean and froze one early blocking follow-up before the final run.

# 5. Matched simulation

Eight profile families model beginner, intermediate, advanced, isolated gap, multiple gaps, weak foundation, uneven mastery and noisy responses. Development used three seeds. Final evaluation used five separate seeds, 12 replicates per family and seed and 480 matched profiles per condition. Policies shared initial mastery and per-item noise, and read only prior simulated observations and catalogue data. Budgets were 6, 12 and 18. Added score SD ranged from zero to 0.25. We included a separate budget-12 sensitivity condition with one assumed +0.15 change after eligible weak practice. It is an intervention assumption and supplies no empirical learning-gain estimate.

**Table 1. Frozen stationary results, budget 12 and added noise SD 0.12.**

{{SELECTION_TABLE}}

The paired recall difference (hybrid minus original) had a 95% stratified profile bootstrap interval of **39.9 to 43.3 percentage points**. The paired MAE difference was **−0.069 to −0.062**. Unrestricted baseline items can elide the gate under the stated comparison rules. Strict baselines never bypass it. The diagnostic fixed and random comparators allow the same class of explicitly diagnostic probes as the hybrid. Their recall exceeded the hybrid by 6.2 and 6.0 points respectively. The hybrid had zero instructional bypasses and used 5.02 diagnostic bypasses per profile with an observed weak prerequisite. There were no unknown-only bypasses at this setting. The original stopped below budget on 51.25% of profiles versus none for the hybrid. It used 8.18 questions and covered 5.26 unique skills. The hybrid used 12 and covered 11.18.

![Figure 4. Recall by budget and estimation error by grading noise.](../07_Figures/coverage-noise.png){width=97%}

Without probes, recall fell to 30.3%. Without the early follow-up, recall reached 72.1% and coverage reached 12 skills. The matched baseline advantage is therefore a meaningful coverage–remediation trade-off. Median or mean selector timing from a JVM is descriptive and is not an end-user latency measurement.

![Figure 5. Lift from diagnostic probes and the coverage cost of an early follow-up.](../07_Figures/ablations-v2.png){width=95%}

# 6. Dataset and annotation

The unchanged corpus has 441 candidate responses, including 351 generated and 90 human-edited responses. Splits contain 265 training, 48 development, 44 seen-test and 84 unseen-test answers. No primary reviews, paired labels or adjudicated gold were available. We preserved all three train/seen-test similarity flags for explicit coordinator review. V3 prioritizes development and held-out rows in the existing blind reviewer assignments and supplies offline packets with local autosave, portable progress backup, keyboard navigation, a scoring calibration exercise and CSV export. Each reviewer has 147 primary cases. An additional 89 reviews provide blind overlap. The gold freeze requires accepted reviews, measured agreement and documented adjudication. Held-out labels stay with the evaluation coordinator.

![Figure 6. Corpus split and provenance from the unchanged audit.](../07_Figures/dataset.png){width=95%}

# 7. Generative assessment and LoRA

The original prompt returns a score, demonstrated and missing skills, controlled misconceptions and evidence. The experimental grader asks for ordered met, partial or missing judgments, a verbatim learner span for each positive judgment, a span for each controlled misconception and any separate factual-error span. Spring validates shape and identifiers, rejects unsupported spans and derives the target skill score. If $p$ is twice the number of met judgments plus the number of partial judgments out of $k$ rubric concepts, the quarter-rounded score before caps is

$$
g=\frac{1}{4}\left\lfloor\frac{4p+k-1}{2k}\right\rfloor.\tag{3}
$$

The grader caps the score at 0.50 for a controlled misconception and 0.75 for a separate factual error. A corrective retry is allowed. Persistent rejection is an abstention, and the service does not record a score. A verified span establishes textual attribution and does not prove it supports the claimed concept. The schema-constrained variant additionally restricts token choices in local inference.

**Table 2. Matched real-inference development probes.** Twelve authored responses span four development-only questions. All-case MAE gives failed calls an absolute error of 1.0. The lexical baseline returns a deterministic score without generation.

{{GRADING_TABLE}}

The original Qwen grader accepted 11/12 with all-case MAE 0.417 and misconception F1 0.667. The schema-constrained grader accepted 3/12 after validating spans. It had accepted-only MAE 0.083 and all-case MAE 0.771. Low accepted-only error coincides with low coverage. The initial rank-8 adapter at checkpoint 42 scored all 12 examples at 0.50 (MAE 0.458). The corrected rank-8 adapter at checkpoint 47 accepted 12/12 (MAE 0.417) and missed all five expected misconception labels.

Exploratory LoRA uses Qwen3-1.7B at revision 70d244cc86ccca08cf5af4e1e306ecf908b1ad5e. The initial teacher attempted 223 eligible train/development answers after excluding ambiguous and adversarial draft categories. Compact grammar restricted its output to concept digits and a misconception index. Validation accepted 84 train and 12 development responses and rejected 127. A distribution audit found that every accepted judgment repeated the 210 prompt example, yielding only 0.50 targets. The reloaded adapter then produced 0.50 on all 12 probes. The initial runs therefore establish a reproducible failure mode in synthetic supervision. The accepted files are separate from the answer corpus. No seen-test or unseen-test response entered either path. Both initial runs used bfloat16, completion-only loss, gradient checkpointing, batch four after accumulation, three epochs and seed 20261125.

**Table 3. Exploratory model training.**

{{TRAIN_TABLE}}

![Figure 7. Training windows and development cross-entropy. Cross-entropy measures fit to the teacher targets.](../07_Figures/lora-learning-curves.png){width=96%}

The initial rank-8 run selected checkpoint 42 using development loss. The initial rank-16 comparison retained checkpoint 63. The corrected rank-8 run at checkpoint 47 used 187 synthetic training targets and 36 development targets. It generated thirteen training judgment patterns, with 133/187 targets at 0.50. All 223 corrected targets had empty misconception arrays, including 77 draft misconception cases across train and development. Evidence strings in the training targets rendered the teacher’s judgment codes as prose. They supplied no learner spans.

The constrained grader made 41 positive concept span attributions absent verbatim from the learner response across twelve well-shaped attempts. In the accepted feature/label injection probe, it attached three extra misconception IDs to the same authentic span. Span matching verifies provenance. Semantic support still requires a separate check. Approximately 60% of serialized corrected training-target bytes are JSON keys and non-string content. This measure detects repeated format. Aggregate cross-entropy alone cannot establish where loss accrued.

# 8. Teaching, local verification and deployment

The V3 classroom sequence preloads one response and submits one answer live. A successful automated rehearsal took 53.76 seconds from submission to the second learner’s Insights. It verified divergent next items, mastery updates and history after signing back in. One earlier live attempt timed out. The demo package includes a 42-second recorded fallback and the verified V2 two-account restart trace.

The teaching review packet presents actual hints next to their diagnosed misconception and selected follow-up. Mechanical checks count exact phrase overlap and catalogue links. Expert ratings of relevance, factuality, clarity, personalization and leakage remain blank. Same-skill follow-up does not guarantee equivalent conceptual difficulty. Learner accounts used for rehearsal are scripted fixtures. No participant data or unassisted post-test outcomes were collected.

The V2 public Cloudflare frontend returned HTTP 200 and both Render requests timed out. The local Qwen, API and frontend responded during the V3 readiness check. The classroom uses the local stack.

# 9. Limitations and reproducibility

The catalogue is small and the simulator defines observed ability through synthetic score distributions. A hard prerequisite gate can remain appropriate for teaching even when it suppresses diagnostic coverage. The proposed early follow-up costs coverage, before or after an assumed score transition. Neither the bootstrapped intervals nor the resulting estimates generalize directly to real students. Quote checks and schema constraints reduce specific forms of failure. They do not establish semantic grading quality. Production grading retains the baseline pending approved evidence.

**Team contributions.** The project task register assigns the question bank and GenAI evaluation to Krish Khatri, learner modeling and adaptive selection to Karishma Doshi, and the frontend, teaching integration and system evaluation to Yuvaraj Nayak. Final contribution attestations remain a team action.

The archive includes frozen simulator results, raw model traces, exploratory adapters and metadata, source and demo verification. The reproduction guide covers approved-label training and evaluator-only held-out scoring.

# References

1. Corbett, A. T., and Anderson, J. R. (1994). Knowledge tracing: Modeling the acquisition of procedural knowledge. *User Modeling and User-Adapted Interaction*, 4, 253–278. [DOI](https://doi.org/10.1007/BF01099821).
2. Weiss, D. J. (1982). Improving measurement quality and efficiency with adaptive testing. *Applied Psychological Measurement*, 6(4), 473–492. [DOI](https://doi.org/10.1177/014662168200600408).
3. Mohler, M., Bunescu, R., and Mihalcea, R. (2011). Learning to grade short answer questions using semantic similarity measures and dependency graph alignments. *ACL-HLT*, 752–762. [ACL Anthology](https://aclanthology.org/P11-1076/).
4. Hu, E. J., et al. (2022). LoRA: Low-rank adaptation of large language models. *ICLR*. [Paper](https://doi.org/10.48550/arXiv.2106.09685).
5. Yang, A., et al. (2025). Qwen3 technical report. arXiv:2505.09388. [DOI](https://doi.org/10.48550/arXiv.2505.09388).
6. Gat, N., and contributors. LM Format Enforcer. [Source and documentation](https://github.com/noamgat/lm-format-enforcer).
7. Geifman, Y., and El-Yaniv, R. (2017). Selective classification for deep neural networks. *NeurIPS*, 30. [Proceedings](https://papers.neurips.cc/paper/2017/hash/4a8423d5e91fda00bb7e46540e2b0cf1-Abstract.html).
8. Bastani, H., et al. (2025). Generative AI without guardrails can harm learning: Evidence from high school mathematics. *PNAS*, 122(26), e2422633122. [DOI](https://doi.org/10.1073/pnas.2422633122).
