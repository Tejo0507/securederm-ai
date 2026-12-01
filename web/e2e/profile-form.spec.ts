import { expect, test } from "./fixtures";
import { FAKE_HOSPITAL, mockApi } from "./mockApi";

/**
 * The account was renamed elsewhere. The form opens on the cached copy and must
 * move to the server's values, not offer to save the old ones over them.
 */
test("the profile form follows the account once it has loaded", async ({ page }) => {
  await page.addInitScript((cached) => {
    localStorage.setItem("hospital", JSON.stringify(cached));
  }, { ...FAKE_HOSPITAL, name: "Old Name", location: "Old Town" });
  let release!: () => void;
  const held = new Promise<void>((resolve) => (release = resolve));
  await mockApi(page, {
    "GET /api/auth/me": async () => {
      await held;
      return { body: FAKE_HOSPITAL };
    },
  });

  await page.goto("/dashboard#settings");
  const name = page.getByLabel("Hospital name");
  await expect(name).toHaveValue("Old Name");

  release();
  await expect(name).toHaveValue(FAKE_HOSPITAL.name);
  await expect(page.getByLabel("Location")).toHaveValue(FAKE_HOSPITAL.location);
  await expect(page.getByRole("button", { name: "Save changes" })).toBeDisabled();
});
