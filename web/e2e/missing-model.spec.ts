import { expect, test } from "./fixtures";
import { mockApi } from "./mockApi";

/**
 * The Training section is a simulation that never writes a model, so a missing
 * model must not send people there to get one.
 */
test("a missing model is not blamed on a run the dashboard cannot do", async ({ page, allowConsole }) => {
  allowConsole(/404 \(Not Found\)/); // the overview's figures are not mocked
  await mockApi(page, {
    "GET /api/model/info": () => ({
      body: {
        available: false, classes: [], image_size: 224, unknown_threshold: 0.55,
        temperature: 1, test_time_augmentation: false, top_k: 3,
      },
    }),
  });
  await page.goto("/dashboard#predict");

  await expect(page.getByText("No trained model is deployed yet")).toBeVisible();
  await expect(page.getByText("The Training section only simulates a run")).toBeVisible();
  await expect(page.getByText("Start a run from the Training section")).toHaveCount(0);

  await page.getByRole("tab", { name: "Overview" }).click();
  await expect(page.getByRole("button", { name: /Simulate federated training/ })).toBeVisible();
});
