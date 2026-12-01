import { expect, test } from "./fixtures";
import { mockApi } from "./mockApi";

/** "Skip to content" moves past the header; it must not change the section. */
test("the skip link keeps the open dashboard section", async ({ page }) => {
  await mockApi(page, {});
  await page.goto("/dashboard#settings");
  const heading = page.getByRole("heading", { level: 1, name: "Settings" });
  await expect(heading).toBeVisible();

  const skip = page.getByRole("link", { name: "Skip to content" });
  await skip.focus();
  await skip.press("Enter");

  await expect(page).toHaveURL(/#main$/);
  await expect(heading).toBeVisible();
  await expect(page.getByRole("tab", { name: "Settings" })).toHaveAttribute("aria-selected", "true");
});
