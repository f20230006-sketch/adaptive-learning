import assert from 'node:assert/strict'
import { randomBytes } from 'node:crypto'
import fs from 'node:fs/promises'
import path from 'node:path'
import { createRequire } from 'node:module'
import { pathToFileURL } from 'node:url'

const playwright = process.env.PLAYWRIGHT_MODULE
  ? createRequire(path.resolve(process.env.PLAYWRIGHT_MODULE, 'package.json'))('./')
  : await import('playwright')
const output = path.resolve(process.argv[2] ?? '.experiment-runs/browser')
await fs.mkdir(output, { recursive: true })
const browser = await playwright.chromium.launch({
  executablePath: process.env.CHROMIUM_EXECUTABLE, headless: true,
})
const evidence = { checks: [], browserErrors: [], apiStatuses: [] }
const started = Date.now()
try {
  const context = await browser.newContext({ viewport: { width: 1440, height: 1000 }, acceptDownloads: true })
  const page = await context.newPage()
  page.setDefaultTimeout(100000)
  page.on('pageerror', error => evidence.browserErrors.push(error.message))
  page.on('response', response => {
    const pathname = new URL(response.url()).pathname
    if (pathname.startsWith('/api/')) evidence.apiStatuses.push([pathname, response.status()])
  })
  const reviewer = process.argv[3]
  if (reviewer) {
    await page.goto(pathToFileURL(path.resolve(reviewer)).href)
    if (await page.getByText('Outside an input', { exact: false }).count()) {
      await page.keyboard.press(']')
      assert.match(await page.locator('#case').textContent(), /Case 2/)
      await page.keyboard.press('[')
      assert.match(await page.locator('#case').textContent(), /Case 1/)
    }
    for (const menu of await page.locator('#case select').all()) {
      if ((await menu.locator('option[value="met"]').count()) > 0) await menu.selectOption('met')
    }
    await page.getByLabel('Evidence required').fill('UI round-trip fixture. Never import as a human review.')
    assert.match(await page.locator('#score').textContent(), /Correctness 1/)
    await page.reload()
    assert.match(await page.locator('#score').textContent(), /Correctness 1/)
    const [download] = await Promise.all([
      page.waitForEvent('download'), page.getByRole('button', { name: 'Export completed CSV' }).click(),
    ])
    const csv = await fs.readFile(await download.path(), 'utf8')
    assert.match(csv, /UI round-trip fixture/)
    const [backup] = await Promise.all([
      page.waitForEvent('download'), page.getByRole('button', { name: 'Back up progress' }).click(),
    ])
    await page.evaluate(() => localStorage.clear())
    await page.reload()
    await page.getByLabel('Restore backup').setInputFiles(await backup.path())
    await page.waitForFunction(() => document.querySelector('#score').textContent === 'Correctness 1')
    evidence.checks.push('Blind packet scoring, autosave after reload, CSV download and backup restore')
  }
  const credentials = {
    email: `browser-demo-${randomBytes(6).toString('hex')}@example.test`,
    password: randomBytes(24).toString('base64url'),
  }
  await page.goto('http://127.0.0.1:5173')
  await page.getByRole('button', { name: 'Create account' }).click()
  await page.getByLabel('Full name').fill('Demo learner')
  await page.getByLabel('Email address').fill(credentials.email)
  await page.getByLabel('Password').fill(credentials.password)
  const registration = page.waitForResponse(response => response.url().endsWith('/api/auth/register'),
    { timeout: 10000 })
  await page.getByRole('button', { name: 'Create account' }).click()
  assert.equal((await registration).status(), 200)
  await page.getByRole('button', { name: 'Sign out', exact: true }).waitFor({ timeout: 10000 })
  await page.screenshot({ path: path.join(output, 'dashboard.png'), fullPage: true })
  await page.getByRole('button', { name: 'Start assessment' }).click()
  const continuation = page.getByRole('button', { name: 'Continue assessment' })
  if (await continuation.count()) await continuation.click()
  await page.getByLabel('Your answer').fill('The label is just another input column the model reads.')
  const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/assessment/answer'))
  await page.getByRole('button', { name: 'Submit answer' }).click()
  const response = await responsePromise
  assert.equal(response.status(), 200)
  const step = await response.json()
  assert.ok(step.evaluation.correctness < .75 && step.hint)
  assert.equal(step.question.skill, 'ml_basics')
  await page.getByRole('heading', { name: 'Feedback on your answer' }).waitFor()
  await page.screenshot({ path: path.join(output, 'feedback.png'), fullPage: true })
  await page.getByRole('button', { name: 'Sign out', exact: true }).click()
  await page.getByLabel('Email address').fill(credentials.email)
  await page.getByLabel('Password').fill(credentials.password)
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  await page.getByRole('button', { name: 'Sign out', exact: true }).waitFor()
  await page.getByRole('button', { name: 'Continue assessment' }).waitFor()
  evidence.checks.push('Vite registration, dashboard, real grade and hint, same-skill follow-up, login/resume')
  await page.getByRole('button', { name: 'Insights' }).click()
  await page.getByRole('heading', { name: 'Recent practice history' }).waitFor()
  await page.locator('.practice-history li').first().waitFor()
  evidence.checks.push('Persisted practice history displays after login')
  await page.getByRole('button', { name: 'Overview' }).click()
  await page.setViewportSize({ width: 432, height: 920 })
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 432)
  await page.screenshot({ path: path.join(output, 'mobile-dashboard.png'), fullPage: true })
  evidence.checks.push('Mobile dashboard fits a 432 pixel viewport')
  assert.deepEqual(evidence.browserErrors, [])
} finally {
  evidence.seconds = (Date.now() - started) / 1000
  await fs.writeFile(path.join(output, 'verification.json'), JSON.stringify(evidence, null, 2) + '\n')
  await browser.close()
}
