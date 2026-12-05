export async function buildV2({ deck, slide, blocks, notes, text, rect, addImage, assetPath,
  screenshotPath, summary, navy, muted }) {
  const p = summary.selection.primary
  const mark = (key) => (100 * p[key].recall).toFixed(1)
  const g = summary.grading
  const base = g['Qwen/Qwen3-1.7B/original']
  const tuned = g['adaptivegen-v2-r8/original']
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
  blocks(s, [['V2 separates the two decisions', 'Admit a diagnostic observation while retaining prerequisites for instruction.']],
    { y: 455, pitch: 115 })
  notes(s, ['Yuvaraj, 0:30–1:20. Contrast detection coverage with the decision to teach an advanced topic.'],
    ['Iteration 2 protocol, V1 project plan and archived simulation.'])

  s = await slide('One loop, two question purposes', 'Each accepted score changes the next selection. A new session retains mastery')
  await addImage(s, assetPath('architecture.png'), 'AdaptiveGen learner and model architecture', 45, 185, 865, 300)
  blocks(s, [['Session history', 'The learner can resume practice, inspect dated scores and start a new round after exhaustion.']],
    { y: 495, pitch: 115 })
  notes(s, ['Yuvaraj, 1:20–2:15. Trace question, answer, model, grade validation and transactional persistence.'],
    ['Spring Boot assessment controller, React insights and architecture diagram.'])

  s = await slide('Coverage comes before repeated practice', 'The frozen hybrid reserves at most one early follow-up for a blocking weakness')
  await addImage(s, assetPath('hybrid-policy.png'), 'Diagnostic and remediation decision order', 52, 178, 418, 465)
  blocks(s, [['Instruction', 'All prerequisites must reach 0.60. A blocking weakness can trigger one eligible follow-up.'],
    ['Diagnostic check', 'Ask one item for an unobserved blocked target and record the bypass. The tutor stays off.'],
    ['End of a round', 'Reuse lifetime mastery when starting the next practice session.']],
    { x: 485, width: 400, y: 203, pitch: 136 })
  notes(s, ['Yuvaraj, 2:15–3:00. Describe the two selection permissions and hand over to Krish.'],
    ['DiagnosticSelection.java and development freeze.'])

  s = await slide('Grading quality needs separate checks', 'Twelve authored development probes. Human-reviewed scoring is pending')
  blocks(s, [
    ['Baseline and adapter', `Accepted ${base.accepted}/12 and ${tuned.accepted}/12 after retry. First-response bare JSON was ${base.bare_json_first}/12 and ${tuned.bare_json_first}/12.`],
    ['Schema and evidence', `The constrained candidate produced bare JSON on ${structured.bare_json_first}/12 and accepted ${structured.accepted}/12 after quote checks.`],
    ['Role of abstention', 'Deterministic scoring uses validated concept judgments. The release keeps the original grader.'],
  ])
  notes(s, ['Krish, 3:00–3:55. Explain why a correct JSON structure can still contain a bad grade.'],
    ['Matched grader traces and V2 summary. Twelve authored probes per configuration.'])

  s = await slide('What the teacher labels taught LoRA', 'Initial teacher targets collapsed to a single 0.50 score')
  await addImage(s, assetPath('lora-learning-curves.png'), 'Rank 8 and rank 16 training and development loss', 45, 186, 860, 306)
  text(s, 'Provisional Results', corrected
    ? 'The exact-count teacher produced 187 train and 36 dev targets. The corrected adapter was reloaded for scoring.'
    : '63 updates in each initial run. Rank 8 was selected at checkpoint 42 and independently reloaded.',
  55, 510, 846, 88, 16)
  notes(s, ['Krish, 3:55–4:40. Mention split isolation and that low held-back teacher loss gives no claim of human agreement.'],
    ['Rank 8 and rank 16 run metadata and teacher acceptance trace.'])

  s = await slide('Live learner demonstration', 'Compare a foundation follow-up with a different next question after a stronger answer')
  await addImage(s, screenshotPath, 'Real local learner feedback and the next question', 327, 187, 581, 413)
  blocks(s, [['Learner A', 'Show the foundation follow-up and its hint.'],
    ['Learner B', 'Show the other trajectory and inspect recent history.']],
    { width: 245, y: 210, pitch: 152 })
  notes(s, ['Krish, 4:40–6:45. Use the warmed model or show these local rehearsal screenshots. Hand off to Karishma.'],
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
    ['Reliable demonstration', 'Use the warmed local stack. The hosted frontend responded, while Render requests timed out during this audit.'],
    ['Research still open', 'Finish blind reviews, adjudicate gold, compare held-out graders, then assess learner outcomes.'],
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
