import { expect, type Page } from "@playwright/test"
import fs from "fs"
import path from "path"
import { fileURLToPath } from "url"
import { test } from "./fixtures"

// User created by the `create_e2e_pages` management command
const USER_EMAIL = "e2e-password-reset@example.com"
const NEW_PASSWORD = "Un-nouveau-mot-de-passe-solide-2026"

const RESET_URL = "/cms-admin/password_reset/"
// The e2e settings write the emails there (see config/settings_test.py)
const EMAILS_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", ".e2e-emails")
const RESET_LINK = /\/cms-admin\/password_reset\/confirm\/[^/\s]+\/[^/\s]+\//

// Submit the form containing the field (the header has a search form too)
async function submitFormOf(page: Page, name: string) {
  await page
    .locator("form", { has: page.locator(`input[name="${name}"]`) })
    .locator("button[type=submit]")
    .click()
}

// Names of the email files written so far
function listEmails(): string[] {
  return fs.existsSync(EMAILS_DIR) ? fs.readdirSync(EMAILS_DIR) : []
}

// Path of the reset link in the newest email sent to the e2e user,
// among the files that are not in `before` (so never an earlier test's email)
function findResetLink(before: Set<string>): string | undefined {
  const emails = listEmails()
    .filter((name) => !before.has(name))
    .map((name) => path.join(EMAILS_DIR, name))
    .sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs)
    .map((file) => fs.readFileSync(file, "utf-8"))
    .filter((content) => content.includes(`To: ${USER_EMAIL}`))
  // The body is quoted-printable: remove the soft line breaks that split the link
  return emails[0]?.replace(/=\r?\n/g, "").match(RESET_LINK)?.[0]
}

// Request a password reset for the e2e user, then open the link of the email
async function openResetLink(page: Page) {
  const before = new Set(listEmails())
  await page.goto(RESET_URL)
  await page.locator('input[name="email"]').fill(USER_EMAIL)
  await submitFormOf(page, "email")
  await expect(page).toHaveURL(/\/password_reset\/done\/$/)

  let link: string | undefined
  await expect.poll(() => (link = findResetLink(before)), { timeout: 10_000 }).toBeTruthy()
  // The token moves from the URL to the session, through a redirect
  await page.goto(link!)
  await expect(page).toHaveURL(/\/password_reset\/confirm\/[^/]+\/set-password\/$/)
}

// The field is rendered with the DSFR markup and a visible label
async function expectDsfrField(page: Page, name: string, type: string) {
  const input = page.locator(`input[name="${name}"]`)
  await expect(input).toBeVisible()
  await expect(input).toHaveAttribute("type", type)
  await expect(input).toHaveClass(/\bfr-input\b/)

  const group = page.locator(".fr-input-group", { has: input })
  await expect(group).toBeVisible()

  const id = await input.getAttribute("id")
  expect(id).toBeTruthy()
  const label = page.locator(`label[for="${id}"]`)
  await expect(label).toBeVisible()
  await expect(label).toHaveClass(/\bfr-label\b/)
  await expect(label).not.toHaveText("")
}

// The field is shown with a DSFR error message
async function expectDsfrError(page: Page, name: string) {
  const group = page.locator(".fr-input-group", { has: page.locator(`input[name="${name}"]`) })
  await expect(group).toHaveClass(/\bfr-input-group--error\b/)
  await expect(group.locator(".fr-error-text")).toBeVisible()
}

test.describe("Password reset", () => {
  test.describe("request form", () => {
    test("shows the email field", async ({ page }) => {
      await page.goto(RESET_URL)
      await expectDsfrField(page, "email", "email")
    })

    test("shows an error on an invalid email", async ({ page }) => {
      await page.goto(RESET_URL)
      await page.locator('input[name="email"]').fill("pas-un-email")
      await submitFormOf(page, "email")
      await expectDsfrError(page, "email")
    })
  })

  test.describe("new password form, from the email link", () => {
    test("shows both password fields", async ({ page }) => {
      await openResetLink(page)
      for (const name of ["new_password1", "new_password2"]) {
        await test.step(name, () => expectDsfrField(page, name, "password"))
      }
    })

    test("shows an error when the passwords differ", async ({ page }) => {
      await openResetLink(page)
      await page.locator('input[name="new_password1"]').fill(NEW_PASSWORD)
      await page.locator('input[name="new_password2"]').fill(`${NEW_PASSWORD}-autre`)
      await submitFormOf(page, "new_password1")
      await expectDsfrError(page, "new_password2")
    })

    test("changes the password", async ({ page }) => {
      await openResetLink(page)
      await page.locator('input[name="new_password1"]').fill(NEW_PASSWORD)
      await page.locator('input[name="new_password2"]').fill(NEW_PASSWORD)
      await submitFormOf(page, "new_password1")
      await expect(page).toHaveURL(/\/password_reset\/complete\/$/)
    })
  })
})
