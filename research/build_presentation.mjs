import fs from 'node:fs/promises'
import path from 'node:path'
import { pathToFileURL } from 'node:url'

const [runtime, skill, assets, screenshotPath, build, output] = process.argv.slice(2).map(p => path.resolve(p))
const [v2Summary, v2Figures] = process.argv.slice(8)
process.env.RUNTIME_NODE_MODULES ??= path.join(runtime, 'node/node_modules')
const { Presentation, PresentationFile } = await import(pathToFileURL(
  path.join(runtime, 'node/node_modules/@oai/artifact-tool/dist/artifact_tool.mjs')).href)
const { makeSpeakerNotesParagraphs, finalizePresentation } = await import(pathToFileURL(
  path.join(skill, 'container_tools/artifact_tool_utils.mjs')).href)
await fs.mkdir(build, { recursive: true })
await fs.mkdir(path.dirname(output), { recursive: true })
const deck = Presentation.create({ slideSize: { width: 960, height: 720 } })
const navy = '#11123F', body = '#293347', muted = '#4C576C'
const colors = ['#F6A922', '#6DBFDB', '#EF3023']
const noLine = { style: 'solid', fill: 'none', width: 0 }

function text(slide, name, value, x, y, w, h, size, options = {}) {
  const box = slide.shapes.add({
    name, geometry: 'textbox', position: { left: x, top: y, width: w, height: h },
    fill: 'none', line: noLine,
  })
  box.text = value
  box.text.style = {
    typeface: 'Arial', fontSize: `${size}pt`, color: body, verticalAlignment: 'middle',
    insets: { left: 0, right: 0, top: 0, bottom: 0 }, ...options,
  }
  return box
}

function rect(slide, name, x, y, w, h, fill) {
  slide.shapes.add({ name, geometry: 'rect',
    position: { left: x, top: y, width: w, height: h }, fill, line: noLine })
}

function rule(slide, y) {
  for (const [index, color] of colors.entries()) rect(slide, 'Campus color rule', 50 + index * 286, y, 286, 2, color)
}

async function addImage(slide, file, description, x, y, w, h) {
  const source = await fs.readFile(file)
  slide.images.add({
    blob: source.buffer.slice(source.byteOffset, source.byteOffset + source.byteLength),
    contentType: file.endsWith('.jpg') ? 'image/jpeg' : 'image/png', alt: description,
    fit: 'contain', position: { left: x, top: y, width: w, height: h },
  })
}

function notes(slide, cues, sources) {
  slide.speakerNotes.text = makeSpeakerNotesParagraphs({ cues, sources })
}

async function slide(title, subtitle) {
  const page = deck.slides.add()
  page.background.fill = '#FFFFFF'
  text(page, 'Title', title, 50, 37, 654, 54, 25, { bold: true, color: navy })
  await addImage(page, path.join(assets, 'bits-header-mark.png'), 'BITS Pilani Dubai Campus mark', 728, 35, 178, 58)
  rule(page, 104)
  if (subtitle) text(page, 'Subtitle', subtitle, 50, 124, 850, 60, 16, { color: muted })
  rule(page, 675)
  text(page, 'Footer', 'AdaptiveGen  /  10 December 2026', 50, 686, 620, 18, 9, { color: muted })
  text(page, 'Page', String(deck.slides.items.length), 840, 686, 65, 18, 9,
    { color: muted, alignment: 'right' })
  return page
}

function blocks(page, rows, { x = 50, y = 191, width = 860, pitch = 120 } = {}) {
  for (const [i, [heading, paragraph]] of rows.entries()) {
    const top = y + i * pitch
    text(page, 'Panel heading', heading, x, top, width, 35, 19, { bold: true, color: navy })
    text(page, 'Panel body', paragraph, x, top + 41, width, pitch - 46, 17,
      { verticalAlignment: 'top' })
  }
}

const cover = deck.slides.add()
cover.background.fill = '#FFFFFF'
await addImage(cover, path.join(assets, 'bits-campus-header.jpg'), 'BITS Pilani Dubai Campus', 0, 0, 960, 250)
text(cover, 'Course and group', 'GENERATIVE AI  /  GROUP P7', 50, 304, 860, 30, 15, { color: muted, bold: true })
text(cover, 'Title', 'AdaptiveGen', 50, 344, 860, 76, 42, { color: navy, bold: true })
text(cover, 'Subtitle', 'Adaptive GenAI-Based Skill Assessment and Personalized Learning', 50, 426, 860, 45, 19)
text(cover, 'Team', 'Yuvaraj Nayak, Krish Khatri and Karishma Doshi', 50, 511, 860, 32, 17)
text(cover, 'Date', '10 December 2026, 2:00–2:15 p.m., S23', 50, 552, 860, 33, 14, { italic: true })
rule(cover, 675)
notes(cover, ['Yuvaraj, 0:00–0:30. Open with the difference between spotting a gap and proving learning.'],
  ['Presentation I and campus artwork supplied in the project workspace.'])

if (v2Summary) {
  const { buildV3 } = await import('./build_presentation_v3_body.mjs')
  const summary = JSON.parse(await fs.readFile(v2Summary, 'utf8'))
  await buildV3({ deck, slide, blocks, notes, text, rect, addImage, screenshotPath, summary, navy, muted,
    assetPath: name => path.join(v2Figures, name) })
} else {
let s = await slide('What we built', 'A free-response assessment loop for Machine Learning fundamentals')
blocks(s, [
  ['Assess reasoning', 'The catalog has 15 skills, 33 questions and 38 controlled misconception labels.'],
  ['Estimate skills and guide practice', 'The API validates grades, tracks evidence and selects a follow-up using the prerequisite graph.'],
  ['Measure what the system does', 'Two simulations and a GPU adapter smoke run are complete. Human scoring and learner outcomes are pending.'],
])
notes(s, ['Yuvaraj, 0:30–1:25. Tie each item back to the first presentation commitments.'],
  ['Project plan, rubric catalog and verification report.'])

s = await slide('One answer changes the next question', 'The model grades against a rubric. Spring Boot owns the learner state')
const flow = [['Free response', 'React learner UI'], ['Rubric grader', 'Qwen or hosted API'],
  ['Validation', 'Score, IDs, evidence'], ['Learner model', 'Mastery and attempts']]
for (const [i, [label, sub]] of flow.entries()) {
  const x = 50 + i * 222
  rect(s, 'Flow accent', x, 217, 181, 4, i % 2 ? colors[1] : navy)
  text(s, 'Flow step', label, x, 233, 205, 34, 17, { bold: true, color: navy })
  text(s, 'Step details', sub, x, 275, 194, 32, 13, { color: muted })
  if (i < flow.length - 1) text(s, 'Connector', '→', x + 186, 247, 38, 31, 18, { color: muted })
}
blocks(s, [
  ['Below 0.75 on an answer', 'A separate teaching prompt generates a hint for the diagnosed gap.'],
  ['Below 0.75 in the skill estimate', 'The selector prefers a different eligible item on that skill before ranking the remaining questions.'],
], { y: 350, pitch: 120 })
notes(s, ['Yuvaraj, 1:25–2:35. Distinguish the single-answer score from the running estimate.',
  'Transition: Krish will show the learner view.'], ['AssessmentService.java and ChatCompletionsModelGateway.java.'])

s = await slide('Learner demonstration', 'Free-text diagnosis, targeted hint and same-skill follow-up')
let hasScreenshot = true
try { await fs.access(screenshotPath) } catch { hasScreenshot = false }
if (hasScreenshot) await addImage(s, screenshotPath, 'Local learner assessment after real model grading', 365, 183, 545, 405)
blocks(s, [
  ['Learner A', 'Try the feature-versus-label misconception. Inspect the hint and answer the follow-up.'],
  ['Learner B', 'Begin with a complete response and compare the next skill and question.'],
  ['Progress', 'Show the updated estimate and resume after signing in again.'],
], { width: hasScreenshot ? 300 : 860, y: 187, pitch: hasScreenshot ? 146 : 113 })
notes(s, ['Krish, 2:35–5:05. Prefer the warmed local Qwen3 base gateway. If it stalls, switch to the saved rehearsal evidence.',
  'Explain that both demonstration accounts use scripted inputs for software verification.'],
  [hasScreenshot ? 'Local browser rehearsal, feedback.png.' : 'Demo runbook and local rehearsal script.'])

s = await slide('Dataset and blind review', '441 candidate answers under rubrics-v1')
blocks(s, [
  ['Recorded provenance', '351 generated answers and 90 human rewrites. The dataset has 265 train, 48 dev, 44 seen-test and 84 unseen-test rows.'],
  ['Independent decisions', 'Each reviewer has 147 primary cases. The 89 second reviews go to different reviewers.'],
  ['Gold label status', 'Human reviews and agreement are pending. Three similar train/seen-test pairs need adjudication.'],
])
notes(s, ['Krish, 5:05–6:00. Explain why edited prose and independent rubric labels solve different problems.'],
  ['Dataset audit, reviewer assignments and DATASET_GUIDE.md.'])

s = await slide('Qwen3 LoRA smoke run', 'Fine-tuning and independent loading verified on the RTX 4080 Laptop GPU')
blocks(s, [
  ['Parameter-efficient configuration', 'Qwen3-1.7B, rank 8 on query and value projections, bfloat16, 1.61 million trainable parameters.'],
  ['Four optimizer updates', 'Eight provisional training cases and two development cases. Peak allocated memory was about 4.4 GiB.'],
  ['Independent inference', 'The base produced JSON on two smoke cases. The adapter produced JSON on one and fenced its response on the other.'],
])
notes(s, ['Krish, 6:00–6:50. Explain why the adapter is evidence of feasibility only.',
  'Transition: Karishma will compare selection behavior across profiles.'],
  ['Qwen smoke run metadata and raw base and adapter predictions. Qwen model card at https://huggingface.co/Qwen/Qwen3-1.7B.'])

s = await slide('Adaptive found more isolated gaps', 'Reproduced scripted result at a budget of 12 questions')
s.charts.add('bar', {
  position: { left: 70, top: 190, width: 815, height: 370 },
  categories: ['Adaptive', 'Fixed order', 'Seeded random'],
  series: [{ name: 'Detected gaps', values: [120, 100, 94], fill: navy }],
  hasLegend: false,
  dataLabels: { showValue: true, position: 'outEnd', textStyle: { fontSize: '15pt' } },
  xAxis: { textStyle: { fontSize: '15pt' } },
  yAxis: { min: 0, max: 150, title: { text: 'Detected gaps (out of 150)' },
    textStyle: { fontSize: '13pt' }, majorGridlines: { style: 'solid', fill: '#DCE3EE', width: 1 } },
})
text(s, 'Limitation', 'One stationary gap per simulated profile. This tests detection within a budget.', 75, 574, 815, 35, 13, { color: muted })
notes(s, ['Karishma, 6:50–7:35. Explain how the scripted grader assigns low scores on the gap and why the result reproduced.'],
  ['SelectionSimulationTest.java and final Maven log.'])

s = await slide('Prerequisites reduced total coverage', 'Broader simulation, 288 matched profiles per setting at budget 12 and added SD 0.12')
blocks(s, [
  ['Gap recall', 'Adaptive 23.4%, fixed order 62.3%, seeded random 57.0%. The gated policy asked 7.51 questions on average.'],
  ['Prerequisite violations per run', 'Adaptive 0.00, fixed 7.63, seeded random 9.99. Both baseline orders may ask blocked items.'],
  ['Observed trade-off', 'Removing the gate raised adaptive recall to 39.7% and violations to 7.93 per run.'],
])
notes(s, ['Karishma, 7:35–8:55. Explain why the isolated-gap result and wider benchmark differ. Mention no teaching effect in the profiles.'],
  ['selection-summary.json, groups for budget 12 and noise 0.12.'])

s = await slide('Deployment and evidence status', 'Public availability and local inference address different parts of the demo')
blocks(s, [
  ['Hosted availability', 'Cloudflare frontend and Render health returned HTTP 200 on 2 December. Render also accepted the frontend origin.'],
  ['Local fallback', 'React, Spring Boot, durable H2 and the local Qwen3 grader run on loopback.'],
  ['Next research milestone', 'Finish review and adjudication, compare graders on both held-out sets, and obtain approval for a learner pilot.'],
])
notes(s, ['Karishma, 8:55–10:00. Close with the recall trade-off and invite questions.'],
  ['Verification report and local demo runbook.'])

s = await slide('Mastery and selection rules', 'Technical backup')
blocks(s, [
  ['Running estimate', 'New mastery = (old mastery × prior attempts + score) ÷ new attempts.'],
  ['Uncertainty', '1 ÷ √(new attempts + 1). The initial values are mastery 0.5 and uncertainty 1.'],
  ['Selection priority', '2 × (1 − mastery) + uncertainty + 0.3 if unassessed − 0.2 × difficulty. Prerequisites need mastery of at least 0.60.'],
])
notes(s, ['Use this slide to explain why the first grade replaces the initial value.'],
  ['SkillProgress.java and AssessmentService.java.'])

s = await slide('Grading failures and safeguards', 'Technical backup')
blocks(s, [
  ['Gateway', 'Reject malformed JSON, wrong field types and out-of-range scores. One retry covers malformed or structurally invalid grading output.'],
  ['Learner state', 'A conflicting or rejected result does not create a saved attempt. Concurrent submissions commit at most one observation.'],
  ['Evaluation', 'The held-out runner records first-attempt validity, final validity, prediction failures and latency.'],
])
notes(s, ['Describe the difference between structural validation and judging whether the model is right.'],
  ['Gateway tests, AssessmentControllerTest.java and GraderEvaluationTest.java.'])

s = await slide('Questions', 'Technical backup')
blocks(s, [
  ['What does the simulation establish?', 'Policy behavior on stationary synthetic profiles under defined budgets and scores.'],
  ['What does the adapter establish?', 'The production schema can be used for completion-only LoRA training and independent inference.'],
  ['What is still needed?', 'Human gold labels, full held-out grading comparisons and a controlled learner study.'],
])
notes(s, ['All speakers, 10:00–15:00. Answer in terms of the evidence available for each claim.'],
  ['Project report and verification report.'])
}

for (const [index, page] of deck.slides.items.entries()) {
  const png = await deck.export({ slide: page, format: 'png', scale: 1 })
  await fs.writeFile(path.join(build, `slide-${String(index + 1).padStart(2, '0')}.png`),
    new Uint8Array(await png.arrayBuffer()))
}
const draft = path.join(build, 'candidate.pptx')
await (await PresentationFile.exportPptx(deck)).save(draft)
const result = await finalizePresentation({
  workspaceDir: path.resolve(build, '../../..'), candidatePath: draft, finalPath: output,
  pythonExecutable: path.join(runtime, 'python/python.exe'),
  integrityValidatorPath: path.join(skill, 'container_tools/inspect_presentation_package_integrity.py'),
  layoutValidatorPath: path.join(skill, 'container_tools/inspect_presentation_layout_geometry.py'),
  layoutArgs: ['--expected-slide-size-emu', '9144000,6858000', '--validate-bullet-geometry'],
  explicitTotalSlideCount: v2Summary ? 14 : 12, requiredNativeChartOwnerSlides: [v2Summary ? 8 : 7],
  materializeLiteralChartWorkbooks: true,
  chartSources: {'ppt/slides/charts/chart1.xml': v2Summary
    ? 'hybrid-final.csv, stationary profiles, budget 12, noise SD 0.12'
    : 'SelectionSimulationTest.java and final-verify.log, budget 12, 150 simulated profiles'},
  fontPolicy: { basis: 'design', families: ['Arial'] },
  verifyArtifactToolImport: true, receiptPath: path.join(build, 'validation.json'),
})
console.log(result)
