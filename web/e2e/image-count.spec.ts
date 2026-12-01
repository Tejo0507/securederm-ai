import { expect, test } from "./fixtures";
import { mockApi } from "./mockApi";

/** One image is "1 image", in the dataset summary and after deleting it. */
test("a single image is counted in the singular", async ({ page }) => {
  let deleted = false;
  await mockApi(page, {
    "GET /api/datasets": () => ({
      body: deleted
        ? []
        : [{ id: 1, name: "Mocked Clinic Dataset", image_count: 1, created_at: "2026-11-30T10:00:00" }],
    }),
    "GET /api/datasets/summary": () => ({
      body: {
        images: 0, total_bytes: 0, formats: {}, quota: 20000, quota_used: 0,
        oldest_upload: null, newest_upload: null,
      },
    }),
    "GET /api/datasets/images": () => ({ body: { total: 0, items: [] } }),
    "DELETE /api/datasets": () => {
      deleted = true;
      return { body: { deleted_images: 1 } };
    },
  });
  await page.goto("/dashboard#data");
  await expect(page.getByText("1 dataset, 1 image in total.")).toBeVisible();

  await page.getByRole("button", { name: "Delete images" }).click();
  await page.getByRole("alertdialog").getByRole("button", { name: "Delete images" }).click();

  await expect(page.getByText("Deleted 1 image", { exact: true })).toBeVisible();
});
