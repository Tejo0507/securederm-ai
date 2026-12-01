import { expect, test } from "./fixtures";
import { mockApi } from "./mockApi";

const SUMMARY = {
  total: 1, unknown: 0, unknown_rate: 0, average_confidence: 0.9,
  first_at: null, last_at: null, by_class: { Burns: 1 }, by_model: [],
};

/** A year the API cannot read is explained; it used to crash the whole page. */
test("an out-of-range history date does not break the page", async ({ page }) => {
  const queries: string[] = [];
  await mockApi(page, {
    "GET /api/predictions/summary": () => ({ body: SUMMARY }),
    "GET /api/predictions/timeline": () => ({ body: { days: 30, series: [] } }),
    "GET /api/predictions": (url) => {
      queries.push(url.search);
      return { body: { total: 0, items: [] } };
    },
  });
  await page.goto("/dashboard#history");
  const to = page.getByLabel("To (UTC)");

  await to.fill("202611-01-01");
  await expect(page.getByText("Enter dates with a four-digit year.")).toBeVisible();
  await expect(page.getByRole("button", { name: "Export CSV" })).toBeDisabled();

  // The very last day has no following day to send as the exclusive bound.
  await to.fill("9999-12-31");
  await expect(page.getByText("Enter dates with a four-digit year.")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Export CSV" })).toBeEnabled();

  await to.fill("2026-11-30");
  await expect.poll(() => queries.at(-1)).toContain("until=2026-12-01");
  expect(queries.filter((q) => q.includes("until=") && !q.includes("until=2026-12-01"))).toEqual([]);
});
