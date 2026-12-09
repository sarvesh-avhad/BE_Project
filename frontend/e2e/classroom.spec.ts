import { test, expect, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { register } from './accounts'

const button = (p: Page, name: string) =>
  (['Quizzes', 'Analytics'].includes(name) ? p.getByRole('navigation') : p).getByRole('button', {
    name,
    exact: true,
  })
test('teacher and two students share one recording with private study tools', async ({
  page: teacher,
  browser,
  baseURL,
}) => {
  test.setTimeout(210000)
  const students = await Promise.all(
    [1, 2].map(async () => {
      const context = await browser.newContext({ baseURL })
      const page = await context.newPage()
      await register(page, 'student')
      return page
    }),
  )
  const [a, b] = students
  const errors: string[] = []
  for (const p of [teacher, a, b]) p.on('pageerror', (e) => errors.push(e.message))
  const email = randomUUID() + '@test.local'
  const password = randomUUID()
  await teacher.goto('/')
  await button(teacher, 'Create account').click()
  await teacher.getByLabel('Full name').fill('Teacher QA')
  await teacher.getByLabel('Account type').selectOption('teacher')
  await teacher.getByLabel('Email').fill(email)
  await teacher.getByLabel('Password').fill(password)
  await button(teacher, 'Register').click()
  await button(teacher, 'Sign out').click()
  await teacher.getByLabel('Email').fill(email)
  await teacher.getByLabel('Password').fill(password)
  await button(teacher, 'Sign in').click()
  await expect(button(teacher, 'Add subject')).toBeVisible()
  if (process.env.CM_SCREENSHOTS) await teacher.screenshot({ path: '../.local/home.png' })
  await button(teacher, 'Add subject').click()
  await teacher.getByLabel('Subject name').fill('Database systems')
  await button(teacher, 'Save').click()
  await teacher.getByRole('button', { name: /Start new session/ }).click()
  await teacher.getByLabel('Lecture title').fill('Understanding keys')
  await button(teacher, 'Save').click()
  const code = await teacher.locator('.roomline b').innerText()
  const join = async (p: Page) => {
    await p.goto('/')
    await p.getByLabel('Session code').fill(code)
    await button(p, 'Join session').click()
    await expect(p.getByRole('heading', { name: 'Understanding keys' })).toBeVisible()
    await expect(p.getByRole('button', { name: /Start recording/ })).toHaveCount(0)
  }
  await join(a)
  await teacher.getByRole('button', { name: /Start recording/ }).click()
  await expect(a.locator('.segment').first()).toBeVisible({ timeout: 45000 })
  await join(b)
  await expect(b.locator('.segment').first()).toBeVisible()
  await expect(teacher.getByText('2 students connected')).toBeVisible()
  await button(a, 'My notes').click()
  await a.getByLabel('Personal note').fill('Only I should see this.')
  await button(a, 'Add note').click()
  await expect(a.getByText('Only I should see this.')).toBeVisible()
  await button(b, 'My notes').click()
  await expect(b.getByText('Only I should see this.')).toHaveCount(0)
  await button(a, 'Discussion').click()
  await button(teacher, 'Discussion').click()
  await a.getByLabel('Message type').selectOption('doubt')
  await a.getByLabel('Message', { exact: true }).fill('Can you explain primary keys?')
  await button(a, 'Send').click()
  await button(teacher, 'Mark resolved').click()
  await expect(a.getByText('Resolved doubt')).toBeVisible()
  await teacher.getByLabel('Message type').selectOption('announcement')
  await teacher.getByLabel('Message', { exact: true }).fill('Quiz coming up')
  await button(teacher, 'Send').click()
  await button(b, 'Discussion').click()
  await expect(b.getByText('Quiz coming up')).toBeVisible()
  for (const p of [teacher, a, b]) await button(p, 'Lecture').click()
  await expect(teacher.locator('.note').first()).toBeVisible({ timeout: 80000 })
  for (const p of students) {
    await expect(p.locator('.note').first()).toBeVisible()
    expect(await p.locator('.note').first().innerText()).toBe(
      await teacher.locator('.note').first().innerText(),
    )
  }
  if (process.env.CM_SCREENSHOTS) await teacher.screenshot({ path: '../.local/room.png' })
  await button(teacher, 'Stop & save').click()
  await expect(teacher.getByText('Recording saved', { exact: true })).toBeVisible()
  await button(teacher, 'Edit shared note').first().click()
  await teacher
    .getByLabel('Shared note', { exact: true })
    .first()
    .fill('Teacher reviewed key definition')
  await button(teacher, 'Save edit').first().click()
  await expect(a.getByText('Teacher reviewed key definition')).toBeVisible()
  await a.reload()
  await expect(a.getByText('Teacher reviewed key definition')).toBeVisible()
  await button(a, 'Bookmark note').first().click()
  await button(a, 'My notes').click()
  await expect(a.getByText('Only I should see this.')).toBeVisible()
  await expect(button(a, 'Replay bookmark')).toBeVisible()
  await button(teacher, 'Quizzes').click()
  await button(teacher, 'Generate quiz').click()
  await expect(button(teacher, 'Publish quiz')).toBeVisible({ timeout: 55000 })
  await teacher.getByLabel('Quiz title').fill('Keys check')
  await teacher.getByLabel(/Time limit in seconds/).fill('120')
  teacher.once('dialog', (d) => d.accept())
  await button(teacher, 'Publish quiz').click()
  await expect(b.getByText('A new quiz is available in Quizzes')).toBeVisible()
  for (const p of students) {
    await button(p, 'Quizzes').click()
    await button(p, 'Start quiz').click()
    const fields = p.locator('fieldset')
    await expect(fields.first()).toBeVisible()
    for (const f of await fields.all()) {
      await f.getByRole('radio').first().check()
      await expect(f.getByRole('radio').first()).toBeChecked()
    }
    p.once('dialog', (d) => d.accept())
    await button(p, 'Submit quiz').click()
    await expect(p.locator('.score')).toBeVisible()
    await expect(p.getByText('Answer key pending teacher release.')).toBeVisible()
  }
  teacher.once('dialog', (d) => d.accept())
  await button(teacher, 'Release answers').click()
  await expect(button(a, 'Review lecture source')).toBeVisible()
  await button(teacher, 'Analytics').click()
  await expect(teacher.getByText('Leaderboard')).toBeVisible()
  await expect(teacher.locator('tbody tr')).toHaveCount(2)
  await expect(teacher.getByText('100%', { exact: true }).first()).toBeVisible()
  await expect(teacher.locator('.graphs svg.recharts-surface')).toHaveCount(3)
  if (process.env.CM_SCREENSHOTS)
    await teacher.screenshot({ path: '../.local/report.png', fullPage: true })
  await button(a, 'Ask AI').click()
  await a.getByLabel('Your question').fill('What is a primary key in a database?')
  await button(a, 'Ask ClassMind').click()
  await a
    .getByRole('button', { name: /Replay \d\d:/ })
    .first()
    .click({ timeout: 50000 })
  await expect(a.locator('.segment.selected').first()).toBeVisible()
  await expect
    .poll(() => a.locator('audio').evaluate((player: HTMLAudioElement) => !player.paused))
    .toBe(true)
  teacher.once('dialog', (d) => d.accept())
  await button(teacher, 'End session').click()
  await expect(b.getByText('ENDED', { exact: true })).toBeVisible()
  await button(teacher, 'Archive').click()
  await expect(a.getByText('ARCHIVED', { exact: true })).toBeVisible()
  await a.reload()
  await button(a, 'Ask AI').click()
  await expect(a.getByText('What is a primary key in a database?')).toBeVisible()
  expect(errors).toEqual([])
  for (const p of students) await p.context().close()
})
