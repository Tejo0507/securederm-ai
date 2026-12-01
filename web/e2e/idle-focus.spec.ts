import { expect, test } from "./fixtures";
import { mockApi } from "./mockApi";

const MINUTE = 60_000;

/** The sign-out warning is modal: Tab stays on its two choices. */
test("keyboard focus stays inside the sign-out warning", async ({ page }) => {
  await page.clock.install();
  await mockApi(page, {});
  await page.goto("/dashboard#settings");
  await expect(page.getByRole("heading", { level: 1, name: "Settings" })).toBeVisible();
  await page.clock.fastForward(14 * MINUTE + 5_000);
  await page.clock.runFor(2_000);

  const warning = page.getByRole("alertdialog", { name: "Still there?" });
  const stay = warning.getByRole("button", { name: "Stay signed in" });
  const signOut = warning.getByRole("button", { name: "Sign out now" });
  await expect(stay).toBeFocused();

  await page.keyboard.press("Tab");
  await expect(signOut).toBeFocused();
  await page.keyboard.press("Tab");
  await expect(stay).toBeFocused();
  await page.keyboard.press("Shift+Tab");
  await expect(signOut).toBeFocused();
});
