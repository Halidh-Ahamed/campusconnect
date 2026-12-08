import { expect, test } from '@playwright/test'

async function login(page, email) {
  await page.goto('/')
  await page.getByLabel('University email').fill(email)
  await page.getByLabel('Password').fill('password123')
  await page.getByRole('button', { name: 'Log in' }).click()
  await expect(page.getByRole('link', { name: 'Find teams' })).toBeVisible()
}

async function logout(page) {
  await page.getByRole('button', { name: 'Log out' }).click()
  await expect(page.getByRole('button', { name: 'Log in' })).toBeVisible()
}

test('apply -> owner accepts -> contacts revealed', async ({ page }) => {
  // Ravi (frontend dev) finds MediBot, which needs React + UI/UX
  await login(page, 'ravi@demo.edu')
  await page.getByRole('link', { name: /MediBot/ }).click()
  await expect(page.getByRole('heading', { name: 'MediBot' })).toBeVisible()
  await page.getByPlaceholder(/Short note/).fill('I can build the chat UI')
  await page.getByRole('button', { name: 'Apply to join' }).click()
  await expect(page.getByText('Application sent')).toBeVisible()
  await logout(page)

  // Asha owns MediBot: sees Ravi ranked with a fit score, accepts
  await login(page, 'asha@demo.edu')
  await page.getByRole('link', { name: 'My stuff' }).click()
  await page.getByRole('link', { name: /MediBot/ }).first().click()
  await expect(page.getByText('I can build the chat UI')).toBeVisible()
  await expect(page.getByLabel(/percent fit/).first()).toBeVisible()
  await expect(page.getByRole('heading', { name: /Complete your team/ })).toBeVisible()
  await page.getByRole('button', { name: 'Accept' }).click()
  await expect(page.getByText('@ravi on Telegram')).toBeVisible()
  await logout(page)

  // Ravi now sees the owner's contact on his dashboard
  await login(page, 'ravi@demo.edu')
  await page.getByRole('link', { name: 'My stuff' }).click()
  await expect(page.getByText('Team owner: @asha on Telegram')).toBeVisible()
})

test('report reaches a moderator who hides the team', async ({ page }) => {
  await login(page, 'meera@demo.edu')
  await page.getByRole('link', { name: /SplitSmart/ }).click()
  await page.getByRole('button', { name: 'Report' }).last().click()
  await page.getByLabel('Reason for the report').fill('looks like spam')
  await page.getByRole('button', { name: 'Send report' }).click()
  await expect(page.getByRole('status')).toContainText('moderator')
  await logout(page)

  await login(page, 'sneha@demo.edu')               // ADMIN_EMAILS in playwright.config.js
  await page.getByRole('link', { name: 'Moderation' }).click()
  await expect(page.getByText('looks like spam')).toBeVisible()
  await page.getByRole('button', { name: 'Hide team' }).click()
  await expect(page.getByText('No open reports.')).toBeVisible()
  await page.getByRole('link', { name: 'Find teams' }).click()
  await expect(page.getByRole('link', { name: /MediBot/ })).toBeVisible()
  await expect(page.getByRole('link', { name: /SplitSmart/ })).toHaveCount(0)
})
