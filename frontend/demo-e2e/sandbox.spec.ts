import { test, expect } from "@playwright/test";

async function openDemo(page: import("@playwright/test").Page) {
  await page.goto("./");
  await expect(
    page.getByRole("heading", { name: "Every transfer leaves a trace." }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Interactive demo" }),
  ).toContainText("Synthetic examples only");
}

test("production demo runs from a subpath without API calls or external requests", async ({
  page,
}) => {
  const unexpected: string[] = [];
  const errors: string[] = [];
  page.on("request", (request) => {
    const url = new URL(request.url());
    if (
      url.pathname.startsWith("/api") ||
      (url.protocol.startsWith("http") && url.hostname !== "127.0.0.1")
    )
      unexpected.push(request.url());
  });
  page.on("pageerror", (error) => errors.push(error.message));
  await openDemo(page);
  await page
    .getByRole("button", { name: "View BTC transaction details" })
    .first()
    .click();
  await expect(page.getByRole("dialog")).toContainText("synthetic_demo");
  await expect(page.getByRole("link", { name: "Block explorer" })).toHaveCount(
    0,
  );
  await page.getByRole("button", { name: "Close details" }).click();
  for (const name of [
    "Exchange flows",
    "Address watchlist",
    "Stablecoins",
    "Alert rules",
    "Notifications",
    "System status",
  ]) {
    await page
      .getByRole("navigation")
      .getByRole("button", { name, exact: true })
      .click();
    await expect(
      page.getByRole("heading", { level: 1, name, exact: true }),
    ).toBeVisible();
    const text = (await page.locator("body").innerText()).replace("中文", "");
    expect(text).not.toMatch(/[\u4e00-\u9fff]/);
  }
  expect(unexpected).toEqual([]);
  expect(errors).toEqual([]);
});

test("demo rules edit in memory and reset on reload", async ({ page }) => {
  await openDemo(page);
  await page
    .getByRole("button", { name: "Try alert rules", exact: true })
    .click();
  await page.locator('input[name="name"]').fill("Sandbox BTC rule");
  await page.locator('input[name="min_amount"]').fill("100");
  await page.locator('input[name="symbols"][value="BTC"]').check();
  await page.getByRole("button", { name: "Create and enable rule" }).click();
  await expect(
    page.locator(".rule-row").filter({ hasText: "Sandbox BTC rule" }),
  ).toBeVisible();
  await page.getByRole("switch", { name: "Enable Sandbox BTC rule" }).uncheck();
  await expect(
    page.getByRole("switch", { name: "Enable Sandbox BTC rule" }),
  ).not.toBeChecked();
  await page.getByRole("button", { name: "Reset demo", exact: true }).click();
  await page
    .getByRole("button", { name: "Try alert rules", exact: true })
    .click();
  await expect(
    page.locator(".rule-row").filter({ hasText: "Sandbox BTC rule" }),
  ).toHaveCount(0);
});

test("language switches immediately, including navigation and event labels, and persists", async ({
  page,
}) => {
  await openDemo(page);
  await page.getByRole("button", { name: "切换为中文" }).click();
  await expect(
    page.getByRole("heading", { name: "每一笔资金，都有迹可循。" }),
  ).toBeVisible();
  await page
    .getByRole("navigation")
    .getByRole("button", { name: "巨鲸实时交易", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: /^巨鲸实时交易/ }),
  ).toBeVisible();
  await expect(
    page.locator("tbody").getByText("交易所流入", { exact: true }).first(),
  ).toBeVisible();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("lang", "zh-CN");
  await expect(
    page.getByRole("heading", { name: "每一笔资金，都有迹可循。" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Switch to English" }).click();
  await expect(
    page.getByRole("heading", { name: "Every transfer leaves a trace." }),
  ).toBeVisible();
});

test("filters, CSV download, address history and notification retry are interactive", async ({
  page,
}) => {
  await openDemo(page);
  await page
    .getByRole("button", { name: "Explore transactions", exact: true })
    .click();
  await page
    .locator(".filter-bar")
    .getByRole("combobox")
    .first()
    .selectOption("BTC");
  await expect(page.locator("tbody tr")).toHaveCount(12);
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export current page CSV" }).click();
  expect((await download).suggestedFilename()).toMatch(
    /whale-transactions-.*\.csv/,
  );
  await page
    .getByRole("navigation")
    .getByRole("button", { name: "Address watchlist", exact: true })
    .click();
  await page.getByRole("button", { name: "View history", exact: true }).click();
  await expect(
    page.getByRole("img", { name: "Observed transaction relationship graph" }),
  ).toBeVisible();
  await expect(page.getByText(/Reported balance/).first()).toBeVisible();
  await page
    .getByRole("navigation")
    .getByRole("button", { name: "Notifications", exact: true })
    .click();
  await page
    .getByRole("button", { name: "Retry delivery", exact: true })
    .click();
  await expect(page.locator(".success-banner")).toContainText(
    "Returned to the delivery queue",
  );
});

test("English demo fits desktop and mobile and produces a shareable screenshot", async ({
  page,
}) => {
  await openDemo(page);
  await expect(
    page.getByRole("img", {
      name: "Monitored asset distribution by USD value",
    }),
  ).toBeVisible();
  await page.screenshot({
    path: "../docs/assets/demo-en.png",
    fullPage: true,
    animations: "disabled",
  });
  await page.setViewportSize({ width: 390, height: 844 });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(391);
  await expect(
    page.getByRole("region", { name: "Interactive demo" }),
  ).toBeVisible();
});
