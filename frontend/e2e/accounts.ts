import { expect, type Page } from '@playwright/test'
import { randomUUID } from 'node:crypto'

export async function register(page: Page, role = 'teacher') {
  const data = { name: role + ' QA', role, email: randomUUID() + '@test.local', password: randomUUID() }
  const res = await page.request.post('/api/auth/register', { headers: { 'X-ClassMind': '1' }, data })
  expect(res.status()).toBe(201)
  return data
}
