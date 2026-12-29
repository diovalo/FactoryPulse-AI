import { test, expect } from "@playwright/test";
test("live fleet, replay, all workspaces and local notes", async ({
  page: p,
  request,
}) => {
  const errors: string[] = [];
  p.on("pageerror", (e) => errors.push(e.message));
  const rows = await (await request.get("/api/v1/engines?cycle=149")).json();
  await p.goto("/");
  const show = async (name: string) => {
    await p.getByRole("link", { name, exact: false }).first().click();
    await expect(p.locator("h1")).toHaveText(name);
  };
  const snap = async (name: string) => {
    await p.waitForTimeout(300);
    await p.screenshot({ path: "../artifacts/" + name + ".png" });
  };
  await expect(p.locator("tbody tr")).toHaveCount(rows.length);
  const chart = p.getByRole("img", { name: "Remaining useful life by engine" });
  await expect(chart.locator("svg")).toBeVisible();
  await snap("overview");
  await chart.click({ position: { x: 58, y: 85 } });
  await expect(p.locator("h1")).toHaveText("Engine Diagnostics");
  await show("Fleet Overview");
  await p.getByLabel("Filter by status").selectOption("critical");
  await expect(p.locator("tbody tr")).toHaveCount(
    rows.filter((r: { status: string }) => r.status === "critical").length,
  );
  await p.getByLabel("Search engines").fill("0000");
  await expect(p.getByText("No engines match", { exact: false })).toBeVisible();
  await p.getByLabel("Search engines").clear();
  const download = p.waitForEvent("download");
  await p.getByLabel("Export filtered CSV").click();
  expect((await download).suggestedFilename()).toContain("csv");
  await p.getByLabel("Replay speed").selectOption("4");
  await p.getByLabel("Play replay").click();
  await expect
    .poll(async () => Number(await p.getByLabel("Replay cycle").inputValue()))
    .toBeGreaterThan(150);
  await p.getByLabel("Pause replay").click();
  await p.getByLabel("Reset replay").click();
  await expect(p.getByLabel("Replay cycle")).toHaveValue("30");
  await p.getByLabel("Next cycle").click();
  await expect(p.getByLabel("Replay cycle")).toHaveValue("31");
  await p.getByLabel("Previous cycle").click();
  await p.getByLabel("Filter by status").selectOption("");
  await p.getByRole("button", { name: "ENG-003", exact: true }).click();
  await expect(p.getByText("Operating settings")).toBeVisible();
  await show("Sensor Explorer");
  await p.getByRole("button", { name: /S04/ }).click();
  await expect(p.locator(".channels [aria-pressed=true]")).toHaveCount(2);
  await p.getByLabel("Play replay").click();
  await expect
    .poll(async () => Number(await p.getByLabel("Replay cycle").inputValue()))
    .toBeGreaterThan(31);
  await p.getByLabel("Pause replay").click();
  await snap("sensor");
  await show("RUL Predictions");
  await p
    .getByLabel("Inference model")
    .selectOption({ label: "Random Forest v3" });
  await p.getByRole("button", { name: /Run batch/ }).click();
  await expect(p.getByText(/Completed at cycle/)).toBeVisible({
    timeout: 30000,
  });
  await show("Model Performance");
  await p.getByLabel("Target policy").selectOption("capped125");
  await p.getByLabel("Evaluation split").selectOption("validation");
  await expect(p.getByText(/3,?272 observations/)).toBeVisible();
  await show("Explainable AI");
  await p.getByLabel("Tree model").selectOption("3");
  await expect(p.getByText("Global importance")).toBeVisible();
  await snap("explanation");
  await show("MLOps Monitoring");
  await p.getByLabel("Drift scenario").selectOption("simulated_sensor_bias");
  const reports = await (await request.get("/api/v1/monitoring/drift")).json();
  const simulated = reports.find(
    (r: { scenario: string }) => r.scenario === "simulated_sensor_bias",
  );
  await expect(
    p.getByText(
      "Prediction distance " + simulated.distances.prediction.toFixed(3),
    ),
  ).toBeVisible();
  await show("Maintenance Planning");
  await p.getByLabel("Review note").fill("Review S11");
  await p.getByText("Save note").click();
  await p.reload();
  await expect(p.getByText("Review S11")).toBeVisible();
  await p.getByRole("button", { name: "Remove" }).click();
  expect(errors).toEqual([]);
});
test("tablet navigation and responsive chart containers", async ({
  page: p,
}) => {
  await p.setViewportSize({ width: 820, height: 1100 });
  await p.goto("/");
  await expect(p.locator("tbody tr")).toHaveCount(20);
  await p.screenshot({ path: "../artifacts/tablet.png" });
  for (const title of [
    "Engine Diagnostics",
    "Sensor Explorer",
    "RUL Predictions",
    "Model Performance",
    "Explainable AI",
    "MLOps Monitoring",
    "Maintenance Planning",
    "Fleet Overview",
  ]) {
    await p.getByLabel("Open navigation").click();
    await p.locator("nav").getByText(title).click();
    await expect(p.locator("h1")).toHaveText(title);
    await expect(p.locator(".panel").first()).toBeVisible();
    expect(
      await p.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(820);
  }
});
test("recover from unavailable API", async ({ page: p }) => {
  await p.route("**/api/v1/models/versions", (r) =>
    r.fulfill({ status: 503, json: { detail: "Registry unavailable" } }),
  );
  await p.goto("/");
  await expect(p.getByText(/Registry unavailable/)).toBeVisible();
  await p.unroute("**/api/v1/models/versions");
  await p.getByText("Retry").click();
  await expect(p.locator("tbody tr")).toHaveCount(20);
});
