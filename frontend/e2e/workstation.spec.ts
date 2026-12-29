import { test, expect } from "@playwright/test";

test("the fleet table starts in view and channels follow replay", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await page.goto("/");
  const row = page.locator("tbody tr").first();
  await expect(row).toBeInViewport();
  await page.getByRole("button", { name: "ENG-003", exact: true }).click();
  await expect(page.locator(".instrument svg")).toBeVisible();
  await page.getByRole("link", { name: "Sensor Explorer" }).click();
  const traces = page.locator(".trace polyline");
  await expect(traces).toHaveCount(21);
  await page.getByLabel("Time window").selectOption("0");
  await page.getByLabel("Reset replay").click();
  const samples = async () =>
    (await traces.first().getAttribute("points"))?.split(" ").length;
  await expect.poll(samples).toBe(30);
  await page.getByLabel("Next cycle").click();
  await expect.poll(samples).toBe(31);
});

test("metric selection changes the ranking rule on a narrow screen", async ({
  page,
}) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await page.goto("/#performance");
  for (const metric of ["rmse", "r2"]) {
    await page.getByLabel("Metric", { exact: true }).selectOption(metric);
    const cells = page.locator("td.measure");
    await expect(cells).toHaveCount(5);
    const scores = (await cells.allTextContents()).map(Number);
    const best = metric === "rmse" ? Math.min(...scores) : Math.max(...scores);
    await expect(page.locator(".leader .measure")).toHaveText(best.toFixed(3));
    expect(
      await page
        .locator(".scroll")
        .evaluate((el) => el.scrollWidth <= el.clientWidth),
    ).toBe(true);
  }
});
