import { test, expect } from "@playwright/test";

async function login(page: import("@playwright/test").Page) {
  await page.goto("/");
  await page
    .getByLabel("工作空间访问令牌")
    .fill("browser-tests-access-token-only-12345");
  await page.getByRole("button", { name: "进入监控工作空间" }).click();
  await expect(
    page.getByRole("heading", { name: "每一笔资金，都有迹可循。" }),
  ).toBeVisible();
}

test("overview shows clearly marked synthetic data and navigable evidence", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await login(page);
  await expect(
    page.getByText(
      "演示界面 · 当前使用独立浏览器测试的合成样本，非实时市场数据。",
    ),
  ).toBeVisible();
  await page.getByRole("button", { name: "查看 BTC 交易详情" }).first().click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await expect(page.getByRole("link", { name: "区块浏览器" })).toHaveAttribute(
    "href",
    /mempool.space/,
  );
  await page.getByRole("button", { name: "关闭详情" }).click();
  await page.screenshot({
    path: "../docs/assets/dashboard.png",
    fullPage: true,
    animations: "disabled",
  });
  expect(errors).toEqual([]);
});

test("rules validate asset-specific quantities and save to real API", async ({
  page,
}) => {
  await login(page);
  await page.getByRole("button", { name: "自定义告警规则" }).click();
  await page.locator('input[name="name"]').fill("Browser BTC rule");
  await page.locator('input[name="min_amount"]').fill("100");
  await page.getByRole("button", { name: "创建并启用规则" }).click();
  await expect(page.getByRole("alert")).toContainText(
    "数量门槛必须且只能选择一种资产",
  );
  await page.locator('input[name="symbols"][value="BTC"]').check();
  await page.getByRole("button", { name: "创建并启用规则" }).click();
  await expect(
    page.locator(".rule-row").filter({ hasText: "Browser BTC rule" }),
  ).toBeVisible();
  await page.getByRole("switch", { name: "启用 Browser BTC rule" }).uncheck();
  await expect(
    page.getByRole("switch", { name: "启用 Browser BTC rule" }),
  ).not.toBeChecked();
});

test("watchlist exposes observed balance and transaction-mediated graph", async ({
  page,
}) => {
  await login(page);
  await page.getByRole("button", { name: "巨鲸地址追踪" }).click();
  const form = page.locator(".add-address-card");
  await form.locator('select[name="blockchain"]').selectOption("ethereum");
  await form.locator('input[name="address"]').fill("0x" + "1".repeat(40));
  await form.locator('input[name="label"]').fill("Browser monitored holder");
  await form.getByRole("button", { name: "添加地址并提醒" }).click();
  await page.getByRole("button", { name: "查看历史" }).click();
  await expect(
    page.getByText("Browser monitored holder · 观察历史"),
  ).toBeVisible();
  await expect(
    page.getByRole("img", { name: "观察地址实际参与交易的资金关系图" }),
  ).toBeVisible();
  await expect(page.getByText(/报告余额/).first()).toBeVisible();
});

test("dead letter can be requeued and settings show truthful collector status", async ({
  page,
}) => {
  await login(page);
  await page.getByRole("button", { name: "通知投递", exact: true }).click();
  await page.getByRole("button", { name: "重新投递" }).click();
  await expect(page.locator(".success-banner")).toContainText(
    "已重新加入发送队列",
  );
  await page.getByRole("button", { name: "系统状态", exact: true }).click();
  await expect(page.getByText("等待配置 API 密钥")).toBeVisible();
  await page.getByRole("button", { name: "稳定币监控", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "稳定币分链事件统计" }),
  ).toBeVisible();
});

test("mobile overview and table remain within viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await login(page);
  await expect(page.locator(".metric-card")).toHaveCount(4);
  const width = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(width).toBeLessThanOrEqual(391);
  await page.screenshot({
    path: "../docs/assets/mobile.png",
    fullPage: true,
    animations: "disabled",
  });
});

test("English locale preserves authenticated workspace and transaction evidence", async ({
  page,
}) => {
  await login(page);
  await page.getByRole("button", { name: "Switch to English" }).click();
  await expect(
    page.getByRole("heading", { name: "Every transfer leaves a trace." }),
  ).toBeVisible();
  await page
    .getByRole("button", { name: "View BTC transaction details" })
    .first()
    .click();
  await expect(page.getByRole("dialog")).toContainText("Sender");
  await expect(
    page.getByRole("link", { name: "Block explorer" }),
  ).toHaveAttribute("href", /mempool.space/);
  await page.reload();
  await expect(
    page.getByRole("heading", { name: "Every transfer leaves a trace." }),
  ).toBeVisible();
  await expect(page.locator("html")).toHaveAttribute("lang", "en");
});

test("rule preset saves actionable stablecoin filters to the real API", async ({
  page,
}) => {
  await login(page);
  await page
    .getByRole("button", { name: "自定义告警规则", exact: true })
    .click();
  const saved = page.waitForResponse(
    (response) =>
      response.url().endsWith("/api/rules") &&
      response.request().method() === "POST",
  );
  await page.getByRole("button", { name: /稳定币铸造 ≥ \$50M/ }).click();
  const response = await saved;
  expect(response.status()).toBe(201);
  const rule = await response.json();
  expect(rule.symbols).toEqual(["USDT", "USDC"]);
  expect(rule.tx_types).toEqual(["mint"]);
  expect(Number(rule.min_usd)).toBe(50000000);
  expect(rule.include_internal).toBe(false);
  await expect(
    page.locator(".rule-row").filter({ hasText: "Stablecoin mint >= $50M" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: /稳定币铸造 ≥ \$50M/ }),
  ).toBeDisabled();
});
