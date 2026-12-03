import assert from 'node:assert/strict'
import { randomBytes } from 'node:crypto'
import fs from 'node:fs/promises'
import path from 'node:path'
import { createRequire } from 'node:module'
import { performance } from 'node:perf_hooks'

const output = path.resolve(process.argv[2])
const playwright = createRequire(path.resolve(process.env.PLAYWRIGHT_MODULE, 'package.json'))('./')
await fs.mkdir(output, { recursive: true })
const browser = await playwright.chromium.launch({ executablePath: process.env.CHROMIUM_EXECUTABLE })
const result = { timing_clock: 'Automated browser actions and inference. Spoken time is separately budgeted.' }
const start = performance.now()
const seconds = (then) => Number(((performance.now() - then) / 1000).toFixed(3))
const snapshot = (page, name) => page.screenshot({ path: path.join(output, name + '.png'), fullPage: true })

async function prepare(letter) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 1000 } })
  const page = await ctx.newPage()
  const credentials = { email: 'class-demo-' + randomBytes(8).toString('hex') + '@example.test',
    password: randomBytes(24).toString('base64url') }
  await page.goto(process.env.ADAPTIVEGEN_DEMO_URL ?? 'http://127.0.0.1:5173')
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Full name').fill('Demo learner ' + letter)
  await page.getByLabel('Email address').fill(credentials.email)
  await page.getByLabel('Password').fill(credentials.password)
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByRole('button', { name: 'Start assessment' }).click()
  await page.getByLabel('Your answer').waitFor()
  return { page, credentials }
}

async function send(page, answer) {
  await page.getByLabel('Your answer').fill(answer)
  const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/assessment/answer'),
    { timeout: 110000 })
  await page.getByRole('button', { name: 'Submit answer' }).click()
  const response = await responsePromise
  assert.equal(response.status(), 200)
  await page.getByRole('heading', { name: 'Feedback on your answer' }).waitFor()
  return response.json()
}

try {
  const a = await prepare('A')
  const b = await prepare('B')
  const strong = await send(b.page, 'A feature is an input and the label is the target the model learns to predict. Which column is the label depends on our task. Floor area could be an input to predict monthly rent, the label.')
  assert.ok(strong.evaluation.correctness >= .75)
  assert.equal(strong.state.skills.ml_basics.attempts, 1)
  assert.equal(strong.state.skills.ml_basics.mastery, strong.evaluation.correctness)
  result.preparation_seconds = seconds(start)
  await a.page.bringToFront()
  const timed = performance.now()
  const weak = await send(a.page, 'The label is just another input column the model reads.')
  result.a_live_feedback_seconds = seconds(timed)
  assert.ok(weak.hint && weak.evaluation.correctness < .60)
  assert.equal(weak.question.skill, 'ml_basics')
  assert.equal(weak.question.purpose, 'REMEDIATION')
  assert.equal(weak.state.skills.ml_basics.mastery, weak.evaluation.correctness)
  assert.notEqual(strong.question.id, weak.question.id)
  result.trajectories = {
    A: { score: weak.evaluation.correctness, next: weak.question.id, purpose: weak.question.purpose,
      hint: true, mastery: weak.state.skills.ml_basics.mastery },
    B: { score: strong.evaluation.correctness, next: strong.question.id, purpose: strong.question.purpose,
      mastery: strong.state.skills.ml_basics.mastery },
  }
  await snapshot(a.page, 'a-feedback')
  await b.page.bringToFront()
  await snapshot(b.page, 'b-feedback')
  await b.page.getByRole('button', { name: 'Insights' }).click()
  await b.page.getByRole('heading', { name: 'Recent practice history' }).waitFor()
  await b.page.locator('.practice-history li').first().waitFor()
  await snapshot(b.page, 'b-insights')
  result.classroom_elapsed_seconds = seconds(timed)
  await b.page.getByRole('button', { name: 'Sign out', exact: true }).click()
  await b.page.getByLabel('Email address').fill(b.credentials.email)
  await b.page.getByLabel('Password').fill(b.credentials.password)
  await b.page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await b.page.getByRole('button', { name: 'Continue assessment' }).waitFor()
  await b.page.getByRole('button', { name: 'Insights' }).click()
  await b.page.locator('.practice-history li').first().waitFor()
  result.relogin_history = true
  if (process.env.ADAPTIVEGEN_EXPECT_TYPED === '1') {
    assert.ok(weak.interventionType && strong.interventionType)
    assert.equal(weak.scoreUpdate.decision, 'ACCEPTED')
    assert.equal(strong.scoreUpdate.updatedMastery, strong.evaluation.correctness)
    result.interventions = [weak.interventionType, strong.interventionType]
    result.score_explanation_verified = true
  }
  if (process.env.ADAPTIVEGEN_RESTART_PRIVATE) {
    await fs.writeFile(process.env.ADAPTIVEGEN_RESTART_PRIVATE, JSON.stringify([
      {credentials:a.credentials,state:weak.state,count:1}, {credentials:b.credentials,state:strong.state,count:1},
    ]))
  }
  result.status = 'passed'
} finally {
  await fs.writeFile(path.join(output, 'classroom.json'), JSON.stringify(result, null, 2) + '\n')
  await browser.close()
}

