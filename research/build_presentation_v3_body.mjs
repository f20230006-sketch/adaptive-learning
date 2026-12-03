export async function buildV3({ deck, slide, blocks, notes, text, rect, addImage, assetPath,
  screenshotPath, summary, navy, muted, unified }) {
  const p = summary.selection.primary
  const mark = (key) => (100 * p[key].recall).toFixed(1)
  const g = summary.grading
  const base = g['Qwen/Qwen3-1.7B/original']
  const structured = g['Qwen/Qwen3-1.7B/grounded-schema']
  const corrected = g['adaptivegen-v2-counted/original']
  let s = await slide('Why a strict gate missed gaps', 'Presentation I called for everyday assessment and targeted practice')
  const nodes = [['Initial evidence', 'Weak foundation detected'], ['Instruction stops', 'Dependent items stay blocked'],
    ['Unknown abilities', 'Gaps elsewhere remain unmeasured']]
  for (const [i, [head, body]] of nodes.entries()) {
    const x = 55 + i * 294
    rect(s, 'Problem step', x, 260, 260, 130, '#ECF2FA')
    text(s, 'Panel heading', head, x + 12, 273, 239, 35, 18, { bold: true, color: navy })
    text(s, 'Problem detail', body, x + 12, 320, 240, 55, 15)
  }
  blocks(s, [['Dataset and review status', unified
      ? 'The app can load 63 questions. Research keeps 441 frozen answers plus 20 separate length probes. Human reference grades are pending.'
      : '441 candidate answers, including 90 human edits. The audit found zero approved human gold labels.']],
    { y: 455, pitch: 115 })
  notes(s, ['Yuvaraj, 0:30–1:20. Contrast detection coverage with the decision to teach an advanced topic.'],
    ['Iteration 2 protocol, V1 project plan and archived simulation.'])

  s = await slide('One loop, two question purposes', 'Each accepted score changes the next selection. A new session retains mastery')
  await addImage(s, assetPath('architecture.png'), 'Learner interface, Spring API, Qwen, catalogue and database', 55, 185, 847, 300)
  blocks(s, [['Session history', unified
    ? 'Learners can inspect why a question was chosen, why mastery changed and which teaching response appeared.'
    : 'The learner can resume practice, inspect dated scores and start a new round after exhaustion.']],
    { y: 495, pitch: 115 })
  notes(s, ['Yuvaraj, 1:20–2:15. Trace question, answer, model, grade validation and transactional persistence.'],
    ['Spring Boot assessment controller, React insights and architecture diagram.'])

  s = await slide('Coverage comes before repeated practice', 'The frozen hybrid reserves at most one early follow-up for a blocking weakness')
  await addImage(s, assetPath('hybrid-policy.png'), 'Diagnostic and remediation decision order', 60, 182, 840, 322)
  blocks(s, [['Keep the 0.60 instructional gate', 'A probe can assess a blocked skill once. It never triggers tutoring. A new practice round keeps lifetime mastery.']],
    { y: 500, pitch: 125 })
  notes(s, ['Yuvaraj, 2:15–3:00. Describe the two selection permissions and hand over to Krish.'],
    ['DiagnosticSelection.java and development freeze.'])

  s = await slide('Grading quality needs separate checks', 'Twelve authored development probes. Human-reviewed scoring is pending')
  blocks(s, [
    ['Original Qwen3', `Accepted ${base.accepted}/12 after retry. All-case MAE 0.417 and misconception F1 0.667.`],
    ['Corrected rank 8 · checkpoint 47', `Accepted ${corrected.accepted}/12. All-case MAE 0.417. All five expected misconception labels missed.`],
    ['Schema-constrained Qwen3', `All 12 replies had valid shape initially. Only ${structured.accepted}/12 survived evidence checks. All-case MAE 0.771.`],
  ])
  notes(s, ['Krish, 3:00–3:55. Explain why a correct JSON structure can still contain a bad grade.'],
    ['Matched grader traces and V2 summary. Twelve authored probes per configuration.'])

  s = await slide('What the teacher labels taught LoRA', 'Initial teacher targets collapsed to a single 0.50 score')
  await addImage(s, assetPath('lora-learning-curves.png'), 'Rank 8 and rank 16 training and development loss', 45, 186, 860, 306)
  text(s, 'Provisional Results', corrected
    ? 'The corrected teacher produced 187 train and 36 dev targets. Every target omitted misconception labels. Loss describes fit to those outputs.'
    : '63 updates in each initial run. Rank 8 was selected at checkpoint 42 and independently reloaded.',
  55, 510, 846, 88, 16)
  notes(s, ['Krish, 3:55–4:40. Mention split isolation and that low held-back teacher loss gives no claim of human agreement.'],
    ['Rank 8 and rank 16 run metadata and teacher acceptance trace.'])

  s = await slide('Live learner demonstration', 'Compare one live foundation follow-up with a preloaded stronger response')
  await addImage(s, screenshotPath, 'Real local learner feedback and the next question', 327, 187, 581, 413)
  blocks(s, [['Learner A', 'Show the foundation follow-up and its hint.'],
    ['Learner B', 'Switch to the preloaded trajectory and open Insights.']],
    { width: 245, y: 210, pitch: 152 })
  notes(s, ['Krish, 4:40–6:45. Submit only A live. Switch to the 42-second recorded sequence at the 60-second grading cue if the live grade is still pending. Hand off to Karishma.'],
    ['V2 local browser rehearsal and two-account API trace.'])

  s = await slide('Hybrid closes part of the coverage gap', '480 frozen profiles, budget 12, added noise SD 0.12')
  const keys = ['original', 'strict_fixed', 'strict_random', 'hybrid', 'diagnostic_fixed', 'diagnostic_random']
  s.charts.add('bar', {
    position: { left: 62, top: 183, width: 840, height: 363 },
    categories: ['Original', 'Strict fixed', 'Strict random', 'Hybrid', 'Diagnostic fixed', 'Diagnostic random'],
    series: [{ name: 'Gap recall (%)', values: keys.map(k => Number(mark(k))), fill: navy }],
    hasLegend: false,
    dataLabels: { showValue: true, position: 'outEnd', textStyle: { fontSize: '12pt' } },
    xAxis: { textStyle: { fontSize: '11pt' } },
    yAxis: { min: 0, max: 90, title: { text: 'Gap recall (%)' }, textStyle: { fontSize: '12pt' } },
  })
  text(s, 'Coverage tradeoff', 'The hybrid used all 12 questions on average. Both diagnostic baselines found more total gaps.', 60, 558, 855, 52, 15, { color: muted })
  notes(s, ['Karishma, 6:45–7:55. Separate strict and diagnostic permission groups. Explain the paired lift from original adaptive.'],
    ['Frozen 48,000-row CSV and stratified paired bootstrap summary.'])

  s = await slide('Diagnostic probing drove the gain', 'The early follow-up reduced how many different skills the selector could check')
  await addImage(s, assetPath('ablations-v2.png'), 'Gap recall by selector and ablation', 62, 188, 835, 370)
  text(s, 'Boundary', 'Zero instructional bypasses. An average of 5.02 declared probes crossed observed weak prerequisites.', 55, 570, 855, 52, 15)
  notes(s, ['Karishma, 7:55–8:55. Explain the no-probe and no-follow-up ablations. Stationary profiles do not learn.'],
    ['V2 selection-summary.json, primary operating point.'])

  s = await slide('What the evidence supports', 'A verified local workflow and a measured policy trade-off')
  blocks(s, [
    ['Testable improvement', 'The hybrid recovered diagnostic coverage and retained the instructional prerequisite rule.'],
    ['Classroom release', unified ? 'The local two-learner rehearsal passed. Learner A received feedback in 11.7 s. The Render health request timed out.'
      : 'Use the warmed local stack and the recorded fallback. The last Render check timed out.'],
    ['Research still open', unified ? 'Prompt-v2 awarded 0.75 with 0.90 confidence to a wrong explanation. Original Qwen remains the classroom grader.'
      : 'Human gold, independent teaching ratings and learning gains remain open. Keep the original Qwen grader.'],
  ])
  notes(s, ['Karishma, 8:55–10:00. Summarize the permission trade-off and invite questions.'],
    ['Local rehearsal, deployment observation, and V2 annotation status.'])

  s = await slide('Machine learning skill graph', 'Fifteen skills and 33 questions')
  await addImage(s, assetPath('skill-graph.png'), 'Full prerequisite graph', 40, 170, 880, 470)
  notes(s, ['Backup. Clarify that question-specific prerequisites are stored alongside each item.'],
    ['backend/src/main/resources/data/skills.json and catalogue.'])

  s = await slide('Question efficiency and score noise', 'Frozen profiles across budgets 6, 12 and 18')
  await addImage(s, assetPath('coverage-noise.png'), 'Comparison by budget and added noise', 50, 182, 860, 382)
  text(s, 'Metric context', 'Timing and uncertainty are reported separately. Simulation does not establish educational benefit.', 60, 567, 850, 53, 14)
  notes(s, ['Backup. Identify the stationary main comparison and the hypothetical +0.15 sensitivity transition.'],
    ['Selection summary, all settings.'])

  if (unified) {
    s = await slide('The expanded bank reproduced the trade-off', '63 questions, 288 development profiles per condition, budget 12')
    blocks(s, [
      ['Gap recall', 'Original adaptive found 19.5% of gaps. Hybrid found 65.9%, diagnostic fixed 71.9%, and diagnostic random 70.2%.'],
      ['Estimation error', 'Hybrid mean absolute error was 0.138. The simulation recorded zero instructional gate bypasses for hybrid.'],
      ['Scope', 'These development profiles used added score noise SD 0.12. The 33-question frozen results remain a separate study.'],
    ])
    notes(s, ['Backup. The complete expanded development table contains 37,440 policy-profile rows.'],
      ['Expanded catalogue development CSV and paired summary.'])

    s = await slide('Model agreement needs human review', 'Seventeen matched V4 development answers and twenty separate length probes')
    blocks(s, [
      ['Archived acceptance', 'Flash-Lite primary accepted 16/17. Local Gemma and original Qwen each accepted 17/17. GPT-5 nano accepted 13/17.'],
      ['Annotation and length probes', 'Three blind packets contain 250 decisions across 196 cases. Probe drafts cover 10 short correct and 10 long wrong or misleading answers.'],
      ['Teaching review', 'Local Qwen returned all four requested teaching formats. Some responses revealed the answer, so independent review remains open.'],
    ])
    notes(s, ['Backup. Agreement and format validation do not establish correctness. No new adapter run used these drafts.'],
      ['V4 matched calibration, unified dataset audit and real local teaching probe.'])
    return
  }

  s = await slide('Corpus and annotation status', '441 candidate responses, zero human gold labels at audit')
  await addImage(s, assetPath('dataset.png'), 'Distribution of corpus partitions and provenance', 55, 183, 850, 337)
  text(s, 'Review next', 'Three independent reviewer assignments, 89 duplicate reviews and three semantic overlap flags.', 60, 544, 850, 62, 15)
  notes(s, ['Backup. Explain why synthetic targets remain separate from approved human labels.'],
    ['Dataset audit and V2 reviewer packet.'])

  s = await slide('Grader acceptance and abstention', 'Exploratory evaluation on the same authored cases')
  await addImage(s, assetPath('grader-probes.png'), 'Grade acceptance and first-attempt JSON counts', 54, 185, 850, 377)
  text(s, 'Audit requirement', 'Review false claims and model abstentions before enabling any alternate grader.', 55, 566, 860, 50, 15)
  notes(s, ['Backup. The lexical control has no response-format metric. Quote matching tests attribution only.'],
    ['V2 grader comparison summary and raw response traces.'])
}
