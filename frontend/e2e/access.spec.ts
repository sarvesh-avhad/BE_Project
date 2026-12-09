import { expect, test } from '@playwright/test'
import { register } from './accounts'

test('logout elsewhere clears an open classroom and stops reconnects', async ({ page }) => {
  await register(page)
  const headers = { 'X-ClassMind': '1' }
  const create = async (url: string, name: string) => {
    const response = await page.request.post(url, { headers, data: { name } })
    expect(response.ok()).toBeTruthy()
    return response.json()
  }
  const subject = await create('/api/subjects', 'Access QA')
  const lecture = await create('/api/subjects/' + subject.id + '/lectures', 'Protected lecture')
  let connections = 0
  page.on('websocket', ws => {
    if (ws.url().endsWith('/events')) connections++
  })
  const ready = page.waitForEvent('websocket', ws => ws.url().endsWith('/events'))
    .then(ws => ws.waitForEvent('framereceived'))
  await page.goto('/#lecture/' + lecture.id)
  await ready
  await expect(page.getByText('Protected lecture').first()).toBeVisible()
  const before = connections
  expect((await page.request.post('/api/auth/logout', { headers })).ok()).toBeTruthy()
  await expect(page.getByRole('heading', { name: 'Welcome back' })).toBeVisible({ timeout: 12000 })
  await expect(page.getByText('Protected lecture')).toHaveCount(0)
  await page.waitForTimeout(1600) // Beyond the 1.2 s reconnect interval.
  expect(connections).toBe(before)
})
