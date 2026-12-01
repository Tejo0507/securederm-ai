import { expect, test } from "./fixtures";
import { FAKE_HOSPITAL, mockApi } from "./mockApi";

/** Leaving the success page cancels its automatic move to the dashboard. */
test("leaving after verifying is not undone by the redirect", async ({ page }) => {
  await page.clock.install();
  await mockApi(page, {
    "POST /api/auth/verify-email": () => ({ body: FAKE_HOSPITAL }),
  });
  await page.goto("/verify-email?token=fresh-token");
  await expect(page.getByRole("heading", { name: "Email verified" })).toBeVisible();
  await page.clock.pauseAt(Date.now() + 100); // hold the redirect while navigating

  await page.getByRole("link", { name: "Back to site" }).click();
  await page.clock.runFor(100);
  await expect(page).toHaveURL(/\/$/);

  // Past the redirect's deadline, then give a navigation it started time to land.
  await page.clock.runFor(5_000);
  await page.clock.resume();
  await page.waitForTimeout(2_000);
  await expect(page).toHaveURL(/\/$/);
});
