import { expect, test } from "./fixtures";
import { mockApi } from "./mockApi";

const status = (loss: number) => ({
  active: true, round: 1, total_rounds: 5, loss,
  logs: ["[Round 1] training locally..."], metrics: [],
});

/** A run that has not reported a loss yet must not show a perfect one. */
test("no training loss is shown before the first one is reported", async ({ page }) => {
  let loss = 0;
  await mockApi(page, { "GET /api/training/status": () => ({ body: status(loss) }) });
  await page.goto("/dashboard#training");
  const card = page.getByText("Current loss").locator("..");

  await expect(page.getByRole("button", { name: "Round 1/5" })).toBeVisible();
  await expect(card).toContainText("None yet");
  await expect(card).not.toContainText("0.0000");

  loss = 2.0512; // the next poll carries the first local loss
  await expect(card).toContainText("2.0512");
});
