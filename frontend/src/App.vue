<script setup lang="ts">
import { t } from "./i18n";
import {
  computed,
  defineAsyncComponent,
  onMounted,
  onUnmounted,
  ref,
  watch,
} from "vue";
import type { EChartsCoreOption } from "echarts/core";
import { accessToken, api, streamState, subscribeEvents } from "./api";
import {
  flowNames,
  localTime,
  observationPeriod,
  money,
  quantity,
  stateNames,
} from "./format";
import type {
  Flows,
  Graph,
  Label,
  Notification,
  Overview,
  Rule,
  Stablecoins,
  Status,
  Transaction,
  WatchAddress,
  WatchHistory,
} from "./types";
import { isDemo, logoUrl } from "./mode";
import { rulePresets, type RulePreset } from "./presets";
const Chart = defineAsyncComponent(() => import("./components/Chart.vue"));
import Icon from "./components/Icon.vue";
import LocaleSwitch from "./components/LocaleSwitch.vue";
import DemoBanner from "./components/DemoBanner.vue";
import TransactionTable from "./components/TransactionTable.vue";

const presetBusy = ref(false);
const token = ref("");
const authenticated = ref(false);
const page = ref("overview");
const now = ref(Date.now());
const symbolFilter = ref("");
const flowFilter = ref("");
const searchFilter = ref("");
const minimumUsd = ref("");
const period = ref(24);
const pageNumber = ref(1);
const pageSize = 30;
const total = ref(0);
const rows = ref<Transaction[]>([]);
const overview = ref<Overview | null>(null);
const flows = ref<Flows | null>(null);
const stablecoins = ref<Stablecoins | null>(null);
const status = ref<Status | null>(null);
const rules = ref<Rule[]>([]);
const watches = ref<WatchAddress[]>([]);
const notifications = ref<Notification[]>([]);
const labels = ref<Label[]>([]);
const selected = ref<Transaction | null>(null);
const history = ref<WatchHistory | null>(null);
const graph = ref<Graph | null>(null);
const loading = ref(false);
const error = ref("");
const notice = ref("");
const periodOptions = [1, 6, 24, 72, 168];
const nav = computed(() => [
  { id: "overview", name: t("情报总览"), icon: "grid", group: "INTELLIGENCE" },
  {
    id: "transactions",
    name: t("巨鲸实时交易"),
    icon: "pulse",
    group: "INTELLIGENCE",
  },
  {
    id: "flows",
    name: t("交易所资金流向"),
    icon: "flow",
    group: "INTELLIGENCE",
  },
  {
    id: "addresses",
    name: t("巨鲸地址追踪"),
    icon: "wallet",
    group: "INTELLIGENCE",
  },
  {
    id: "stablecoins",
    name: t("稳定币监控"),
    icon: "coin",
    group: "INTELLIGENCE",
  },
  {
    id: "rules",
    name: t("自定义告警规则"),
    icon: "sliders",
    group: "OPERATIONS",
  },
  {
    id: "notifications",
    name: t("通知投递"),
    icon: "bell",
    group: "OPERATIONS",
  },
  {
    id: "settings",
    name: t("系统状态"),
    icon: "settings",
    group: "OPERATIONS",
  },
]);
const isCollecting = computed(
  () =>
    status.value?.collector.status === "connected" &&
    !status.value.collector.heartbeat_stale,
);
const statusLabel = computed(() =>
  status.value?.collector.heartbeat_stale
    ? t("采集心跳已过期")
    : stateNames.value[status.value?.collector.status || "not_started"] ||
      t("状态未知"),
);
const visibleRows = computed(() => {
  const term = searchFilter.value.trim().toLowerCase();
  return rows.value.filter(
    (item) =>
      !term ||
      [
        item.tx_hash,
        item.from_owner,
        item.to_owner,
        item.symbol,
        ...item.addresses.map((address) => address.address),
      ].some((value) => value.toLowerCase().includes(term)),
  );
});
const exchangeTotal = computed(
  () =>
    flows.value?.exchanges.reduce(
      (sum, item) => sum + Number(item.inflow_usd) + Number(item.outflow_usd),
      0,
    ) || 0,
);
let refreshTimer: number | undefined;
let clockTimer: number | undefined;
let eventRefreshTimer: number | undefined;
let abort: AbortController | undefined;
let busy = false;

async function invoke<T>(
  fn: () => Promise<T>,
  successMessage?: string,
): Promise<T | undefined> {
  error.value = "";
  try {
    const result = await fn();
    if (successMessage) notice.value = successMessage;
    return result;
  } catch (failure) {
    error.value = failure instanceof Error ? failure.message : t("请求失败");
    return undefined;
  }
}
function transactionQuery() {
  const params = new URLSearchParams({
    page: String(page.value === "transactions" ? pageNumber.value : 1),
    page_size: String(page.value === "transactions" ? pageSize : 6),
  });
  if (symbolFilter.value) params.set("symbol", symbolFilter.value);
  if (flowFilter.value) params.set("flow", flowFilter.value);
  if (minimumUsd.value) params.set("min_usd", minimumUsd.value);
  return params.toString();
}
async function loadCore() {
  if (busy) return;
  busy = true;
  loading.value = true;
  try {
    const result = await Promise.all([
      api<Status>("/system/status"),
      api<Overview>(`/analytics/overview?hours=${period.value}`),
      api<Flows>(`/analytics/flows?hours=${period.value}`),
      api<{ items: Transaction[]; total: number }>(
        `/transactions?${transactionQuery()}`,
      ),
      api<Rule[]>("/rules"),
      api<WatchAddress[]>("/watchlist"),
      api<{ items: Notification[]; total: number }>(
        "/notifications?page_size=30",
      ),
      api<Label[]>("/labels"),
      api<Stablecoins>(`/analytics/stablecoins?hours=${period.value}`),
    ]);
    status.value = result[0];
    overview.value = result[1];
    flows.value = result[2];
    rows.value = result[3].items;
    total.value = result[3].total;
    rules.value = result[4];
    watches.value = result[5];
    notifications.value = result[6].items;
    labels.value = result[7];
    stablecoins.value = result[8];
    authenticated.value = true;
  } finally {
    loading.value = false;
    busy = false;
  }
}
async function login() {
  accessToken.value = token.value.trim();
  if (!accessToken.value) {
    error.value = t("请输入工作空间访问令牌");
    return;
  }
  const connected = await invoke(async () => {
    await loadCore();
    return true;
  });
  if (connected) {
    if (!isDemo) sessionStorage.setItem("cwm-access-token", accessToken.value);
    abort?.abort();
    abort = new AbortController();
    void subscribeEvents(abort.signal, () => {
      window.clearTimeout(eventRefreshTimer);
      eventRefreshTimer = window.setTimeout(() => void reload(), 400);
    });
  }
}
async function reload() {
  if (authenticated.value) await invoke(loadCore);
}
async function changePage(value: string) {
  page.value = value;
  pageNumber.value = 1;
  await reload();
}
async function openTransaction(item: Transaction) {
  const result = await invoke(() =>
    api<Transaction>(`/transactions/${encodeURIComponent(item.id)}`),
  );
  if (result) selected.value = result;
}
async function addPreset(preset: RulePreset) {
  if (
    presetBusy.value ||
    rules.value.some((rule) => rule.name === preset.rule.name)
  )
    return;
  presetBusy.value = true;
  try {
    const result = await invoke(
      () =>
        api<Rule>("/rules", {
          method: "POST",
          body: JSON.stringify(preset.rule),
        }),
      t("告警规则已创建"),
    );
    if (result) await reload();
  } finally {
    presetBusy.value = false;
  }
}
async function createRule(event: Event) {
  const form = event.currentTarget as HTMLFormElement;
  const data = new FormData(form);
  const symbols = data
    .getAll("symbols")
    .map((value) => String(value).toUpperCase());
  const body = {
    name: String(data.get("name")).trim(),
    enabled: true,
    notify: data.get("notify") === "on",
    symbols,
    min_usd: String(data.get("min_usd") || "") || null,
    min_amount: String(data.get("min_amount") || "") || null,
    exchanges: data.getAll("exchanges"),
    tx_types: data.getAll("types"),
    flows: data.get("flow") ? [data.get("flow")] : [],
    min_score: Number(data.get("min_score") || 0),
    include_internal: false,
  };
  if (body.min_amount && symbols.length !== 1) {
    error.value = t("数量门槛必须且只能选择一种资产");
    return;
  }
  const result = await invoke(
    () => api<Rule>("/rules", { method: "POST", body: JSON.stringify(body) }),
    t("告警规则已创建"),
  );
  if (result) {
    form.reset();
    await reload();
  }
}
async function saveWatch(event: Event) {
  const form = event.currentTarget as HTMLFormElement;
  const data = Object.fromEntries(new FormData(form));
  const result = await invoke(
    () =>
      api<WatchAddress>("/watchlist", {
        method: "POST",
        body: JSON.stringify({
          blockchain: data.blockchain,
          address: data.address,
          label: data.label,
          dormant_days: Number(data.dormant_days || 180),
          enabled: true,
          notify: true,
        }),
      }),
    t("观察地址已添加"),
  );
  if (result) {
    form.reset();
    await reload();
  }
}
async function removeWatch(item: WatchAddress) {
  if (!window.confirm(t("移除观察地址“{v0}”？", { v0: item.label }))) return;
  await invoke(async () => {
    await api(`/watchlist/${encodeURIComponent(item.id)}`, {
      method: "DELETE",
    });
    await loadCore();
  }, t("观察地址已移除"));
}
async function inspectAddress(item: WatchAddress) {
  const result = await invoke(() =>
    Promise.all([
      api<WatchHistory>(`/watchlist/${encodeURIComponent(item.id)}/history`),
      api<Graph>(`/watchlist/${encodeURIComponent(item.id)}/graph`),
    ]),
  );
  if (result) {
    history.value = result[0];
    graph.value = result[1];
  }
}
async function deleteRule(rule: Rule) {
  if (!window.confirm(t("删除规则“{v0}”？", { v0: rule.name }))) return;
  await invoke(async () => {
    await api(`/rules/${encodeURIComponent(rule.id)}`, { method: "DELETE" });
    await loadCore();
  }, t("规则已删除"));
}
async function setRule(rule: Rule, value: boolean) {
  const { id, ...body } = rule;
  await invoke(async () => {
    await api(`/rules/${encodeURIComponent(id)}`, {
      method: "PUT",
      body: JSON.stringify({ ...body, enabled: value }),
    });
    await loadCore();
  });
}
async function retry(id: string) {
  await invoke(async () => {
    await api(`/notifications/${encodeURIComponent(id)}/retry`, {
      method: "POST",
    });
    await loadCore();
  }, t("已重新加入发送队列"));
}
async function saveLabel(event: Event) {
  const form = event.currentTarget as HTMLFormElement;
  const data = new FormData(form);
  const body = {
    blockchain: data.get("blockchain"),
    address: data.get("address"),
    owner: data.get("owner"),
    exchange: data.get("exchange") || null,
  };
  const result = await invoke(
    () => api<Label>("/labels", { method: "POST", body: JSON.stringify(body) }),
    t("机构标签已保存，新交易将使用此标签"),
  );
  if (result) {
    form.reset();
    await reload();
  }
}
async function removeLabel(label: Label) {
  if (!window.confirm(t("删除“{v0}”的地址标签？", { v0: label.owner }))) return;
  await invoke(async () => {
    await api(`/labels/${encodeURIComponent(label.id)}`, { method: "DELETE" });
    await loadCore();
  }, t("地址标签已删除"));
}
function exportCsv() {
  const header = [
    "blockchain",
    "tx_hash",
    "timestamp_utc",
    "symbol",
    "amount",
    "value_usd",
    "from",
    "to",
    "flow",
    "attention_score",
  ];
  const fields = (item: Transaction) => [
    item.blockchain,
    item.tx_hash,
    item.timestamp,
    item.symbol,
    item.amount,
    item.value_usd,
    item.from_owner,
    item.to_owner,
    item.flow,
    item.attention_score,
  ];
  const safe = (value: string | number) => {
    const s = String(value);
    return /^[=+@\-\t\r]/.test(s) ? "'" + s : s;
  };
  const csv = [header, ...visibleRows.value.map(fields)]
    .map((line) =>
      line.map((value) => `"${safe(value).replace(/"/g, '""')}"`).join(","),
    )
    .join("\r\n");
  const url = URL.createObjectURL(
    new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }),
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = `whale-transactions-${new Date().toISOString().slice(0, 10)}.csv`;
  link.click();
  URL.revokeObjectURL(url);
  notice.value = t("已导出当前页面交易 CSV");
}
function logout() {
  abort?.abort();
  sessionStorage.removeItem("cwm-access-token");
  accessToken.value = "";
  token.value = "";
  authenticated.value = false;
  selected.value = null;
  rows.value = [];
  notice.value = "";
}

const inflowOption = computed<EChartsCoreOption>(() => {
  const times = [
    ...new Set(flows.value?.series.map((item) => item.timestamp) ?? []),
  ];
  const exchanges = flows.value?.exchanges.map((item) => item.exchange) ?? [];
  const colors = ["#55d6a5", "#8a99ed", "#e3b36b", "#64aff1", "#b48add"];
  return {
    tooltip: {
      trigger: "axis",
      backgroundColor: "#171f23",
      borderColor: "#344047",
      textStyle: { color: "#edf4f2", fontSize: 11 },
    },
    legend: {
      bottom: 0,
      textStyle: { color: "#8a999d", fontSize: 10 },
      itemWidth: 12,
      itemHeight: 6,
    },
    grid: { top: 20, left: 10, right: 12, bottom: 42, containLabel: true },
    xAxis: {
      type: "category",
      boundaryGap: false,
      data: times.map((value) =>
        new Date(value).toLocaleTimeString("zh-CN", {
          hour: "2-digit",
          minute: "2-digit",
        }),
      ),
      axisLine: { lineStyle: { color: "#273036" } },
      axisTick: { show: false },
      axisLabel: { color: "#7d8c92", fontSize: 10 },
    },
    yAxis: {
      type: "value",
      splitLine: { lineStyle: { color: "#253037", type: "dashed" } },
      axisLabel: {
        color: "#7d8c92",
        fontSize: 10,
        formatter: (value: number) => money(value, true),
      },
    },
    series: exchanges.map((exchange, i) => ({
      name: exchange,
      type: "line",
      smooth: false,
      showSymbol: true,
      symbolSize: 5,
      lineStyle: { width: 2, color: colors[i] },
      itemStyle: { color: colors[i] },
      data: times.map((time) => {
        const point = flows.value?.series.find(
          (item) => item.exchange === exchange && item.timestamp === time,
        );
        return point ? Number(point.inflow_usd) : null;
      }),
    })),
  };
});
const distributionOption = computed<EChartsCoreOption>(() => ({
  tooltip: {
    trigger: "item",
    backgroundColor: "#171f23",
    borderColor: "#344047",
    textStyle: { color: "#edf4f2" },
  },
  color: ["#e5af66", "#8a99ed", "#55d6a5", "#64aff1", "#b48add", "#ec7b7b"],
  series: [
    {
      type: "pie",
      radius: ["67%", "85%"],
      center: ["50%", "50%"],
      itemStyle: { borderColor: "#121a20", borderWidth: 4, borderRadius: 3 },
      label: { show: false },
      data: (overview.value?.assets ?? []).map((item) => ({
        name: item.symbol,
        value: Number(item.value_usd),
      })),
    },
  ],
}));
const graphOption = computed<EChartsCoreOption>(() => ({
  tooltip: { renderMode: "richText" },
  series: [
    {
      type: "graph",
      layout: "force",
      roam: true,
      draggable: true,
      force: { repulsion: 180, edgeLength: 85 },
      data: (graph.value?.nodes ?? []).map((node) => ({
        ...node,
        itemStyle: { color: node.category ? "#8a99ed" : "#55d6a5" },
        label: {
          show: true,
          color: "#aabac1",
          fontSize: 10,
          position: "bottom",
        },
      })),
      links: graph.value?.links ?? [],
      lineStyle: { color: "#667983", opacity: 0.7, curveness: 0.08 },
      edgeSymbol: ["none", "arrow"],
      edgeSymbolSize: 6,
      emphasis: { focus: "adjacency" },
    },
  ],
}));
watch([symbolFilter, flowFilter, minimumUsd, period], () => {
  pageNumber.value = 1;
  void reload();
});
watch(pageNumber, () => {
  if (page.value === "transactions") void reload();
});
onMounted(() => {
  clockTimer = window.setInterval(() => {
    now.value = Date.now();
  }, 15000);
  const saved = isDemo
    ? "browser-only-demo"
    : sessionStorage.getItem("cwm-access-token");
  if (saved) {
    token.value = saved;
    void login();
  }
  refreshTimer = window.setInterval(() => {
    if (authenticated.value) void reload();
  }, 15000);
});
onUnmounted(() => {
  window.clearInterval(refreshTimer);
  window.clearInterval(clockTimer);
  window.clearTimeout(eventRefreshTimer);
  abort?.abort();
});
</script>
<template>
  <div class="app-shell">
    <aside v-if="authenticated" class="sidebar">
      <a
        class="brand"
        href="https://github.com/Elsa-is-My-Muse/crypto-whale-monitor"
        target="_blank"
        rel="noreferrer"
        ><img :src="logoUrl" width="40" height="40" alt="" /><span
          class="brand-word"
          >WHALE<span>ON-CHAIN INTELLIGENCE</span></span
        ><span class="brand-version">v0.2</span></a
      >
      <div class="sidebar-account">
        <span class="account-avatar"><Icon name="shield" :size="17" /></span>
        <div>
          <strong>{{ t("个人工作空间") }}</strong><small
            >SELF-HOSTED INSTANCE</small
          >
        </div>
        <i class="status-dot dot-green"></i>
      </div>
      <nav class="nav-list" :aria-label="t('主导航')">
        <template v-for="(item, index) in nav" :key="item.id"
          ><div
            v-if="index === 0 || item.group !== nav[index - 1]?.group"
            class="nav-group"
          >
            {{ item.group }}
          </div>
          <button
            class="nav-item"
            :aria-label="item.name"
            :title="item.name"
            :class="{ active: page === item.id }"
            @click="changePage(item.id)"
          >
            <Icon :name="item.icon" :size="18" /><span>{{ item.name }}</span
            ><span
              v-if="
                item.id === 'notifications' &&
                notifications.some((n) => n.status === 'dead')
              "
              class="nav-count"
              >!</span
            ><i
              v-else-if="item.id === 'transactions' && isCollecting"
              class="nav-live"
            ></i></button
        ></template>
      </nav>
      <div class="sidebar-bottom">
        <div class="api-plan">
          <div class="api-plan-head">
            <span class="api-plan-icon"><Icon name="pulse" :size="19" /></span
            ><span
              >{{ isDemo ? "SYNTHETIC SANDBOX" : "Whale Alert API"
              }}<small>{{
                isDemo ? t("浏览器内合成样本") : t("官方实时数据源")
              }}</small></span
            >
          </div>
          <div class="api-state">
            <i
              class="status-dot"
              :class="isCollecting ? 'dot-green' : 'dot-amber'"
            ></i
            >{{ statusLabel }}
          </div>
          <button class="api-plan-link" @click="changePage('settings')">
            {{ t("查看连接状态") }} <Icon name="arrow" :size="14" />
          </button>
        </div>
        <div class="sidebar-meta">
          <span>OPEN SOURCE · MIT</span
          ><a
            href="https://github.com/Elsa-is-My-Muse/crypto-whale-monitor"
            target="_blank"
            rel="noreferrer"
            >GitHub <Icon name="external" :size="12"
          /></a>
        </div>
      </div>
    </aside>
    <main class="main-area" :class="{ 'main-unauthenticated': !authenticated }">
      <DemoBanner v-if="isDemo" @navigate="changePage" />
      <div v-if="!authenticated" class="login-language"><LocaleSwitch /></div>
      <header v-if="authenticated" class="topbar">
        <div class="breadcrumb">
          <span>WORKSPACE</span><Icon name="chevron" :size="13" /><strong>{{
            nav.find((item) => item.id === page)?.name
          }}</strong>
        </div>
        <div class="topbar-right">
          <LocaleSwitch />
          <label class="period-select"
            >{{ t("观察窗口")
            }}<select v-model.number="period" :aria-label="t('统计周期')">
              <option v-for="hour in periodOptions" :key="hour" :value="hour">
                {{ t("过去") }} {{ observationPeriod(hour) }}
              </option>
            </select></label
          ><span class="header-divider"></span
          ><span class="live-indicator"
            ><i :class="{ 'is-live': isCollecting }"></i>{{ statusLabel }}</span
          ><button
            class="icon-button"
            :aria-label="t('立即刷新')"
            @click="reload"
          >
            <Icon name="refresh" :size="17" /></button
          ><button
            v-if="!isDemo"
            class="user-pill"
            :title="t('退出登录')"
            @click="logout"
          >
            <span class="user-avatar">W</span><span>{{ t("管理员") }}</span
            ><Icon name="chevron" :size="13" />
          </button>
        </div>
      </header>
      <section v-if="error" class="message-banner error-banner" role="alert">
        <Icon name="pulse" :size="16" /><span>{{ error }}</span
        ><button
          class="icon-button"
          :aria-label="t('关闭错误')"
          @click="error = ''"
        >
          <Icon name="close" :size="15" />
        </button>
      </section>
      <section
        v-if="notice"
        class="message-banner success-banner"
        role="status"
      >
        <Icon name="check" :size="16" /><span>{{ notice }}</span
        ><button
          class="icon-button"
          :aria-label="t('关闭提示')"
          @click="notice = ''"
        >
          <Icon name="close" :size="15" />
        </button>
      </section>
      <section
        v-if="authenticated && status?.gaps.length"
        class="message-banner warning-banner"
        role="alert"
      >
        <Icon name="pulse" :size="16" /><span>{{
          t("采集器存在超出重放窗口的数据缺口，观察期间可能有交易缺失。")
        }}</span
        ><button class="text-button" @click="changePage('settings')">
          {{ t("查看记录") }}
        </button>
      </section>
      <section
        v-if="authenticated && !isDemo && !status?.api_key_configured"
        class="message-banner warning-banner"
      >
        <Icon name="settings" :size="16" /><span>{{
          t("配置 Whale Alert API 密钥后，系统将自动开始采集真实链上事件。")
        }}</span
        ><button class="text-button" @click="changePage('settings')">
          {{ t("配置指南") }} <Icon name="arrow" :size="13" />
        </button>
      </section>

      <section v-if="!authenticated" class="login-wrap">
        <div class="login-panel">
          <img
            class="login-logo"
            :src="logoUrl"
            width="58"
            height="58"
            alt="Crypto Whale Monitor"
          /><span class="eyebrow"
            ><i></i> OPEN-SOURCE ON-CHAIN INTELLIGENCE</span
          >
          <h1>
            {{ t("读懂资金流向，") }}<br /><em>{{ t("洞察链上异动。") }}</em>
          </h1>
          <p class="login-lede">
            {{ t("从巨鲸转账到交易所流向，让每一个信号有迹可循。") }}<br />{{
              t("实时采集 · 透明规则 · 可靠通知")
            }}
          </p>
          <form class="login-form" @submit.prevent="login">
            <label for="admin-token">{{ t("工作空间访问令牌") }}</label>
            <div class="login-input">
              <Icon name="shield" :size="17" /><input
                id="admin-token"
                v-model="token"
                type="password"
                autocomplete="current-password"
                minlength="24"
                required
                placeholder="ADMIN_API_TOKEN"
              />
            </div>
            <button class="login-submit" :disabled="loading" type="submit">
              {{ loading ? t("正在连接…") : t("进入监控工作空间") }}
              <Icon name="arrow" :size="16" />
            </button>
          </form>
          <div class="login-foot">
            <span
              ><i class="status-dot dot-green"></i>
              {{ t("自部署 · 数据由你掌控") }}</span
            ><span>MIT LICENSE</span>
          </div>
          <a
            class="login-github"
            href="https://github.com/Elsa-is-My-Muse/crypto-whale-monitor"
            target="_blank"
            rel="noreferrer"
            >{{ t("查看开源项目与部署指南") }} <Icon name="external" :size="14"
          /></a>
        </div>
        <div class="login-aside" aria-hidden="true">
          <span class="orbit orbit-one"></span
          ><span class="orbit orbit-two"></span
          ><span class="orbit orbit-three"></span
          ><span class="radar-sweep"></span>
          <div class="radar-center">
            <img :src="logoUrl" width="76" height="76" alt="" />
          </div>
          <span class="radar-mark mark-one"
            ><i></i> BTC <small>BITCOIN</small></span
          ><span class="radar-mark mark-two"
            ><i></i> ETH <small>ETHEREUM</small></span
          ><span class="radar-mark mark-three"
            ><i></i> USDT <small>STABLECOIN</small></span
          >
          <div class="radar-caption">
            FOLLOW THE FLOW.<br /><span>CRYPTO WHALE MONITOR / 001</span>
          </div>
        </div>
      </section>
      <template v-else>
        <section
          v-if="rows.some((tx) => tx.source === 'synthetic_fixture')"
          class="message-banner warning-banner"
          role="status"
        >
          {{
            t("演示界面 · 当前使用独立浏览器测试的合成样本，非实时市场数据。")
          }}
        </section>
        <div v-if="page === 'overview'" class="page-container">
          <div class="page-heading">
            <div>
              <span class="eyebrow"
                >INTELLIGENCE OVERVIEW <i class="eyebrow-line"></i
              ></span>
              <h1>
                {{ t("每一笔资金，都有迹可循。")
                }}<span class="heading-spark">✳</span>
              </h1>
              <p>
                {{ t("你的链上资金观察台") }}
                <span class="heading-separator">/</span>
                {{ localTime(new Date(now).toISOString()) }}
                {{ t("· 本地时间") }}
              </p>
            </div>
            <button class="secondary-button" @click="exportCsv">
              <Icon name="external" :size="15" />{{ t("导出交易") }}
            </button>
          </div>
          <div class="metric-grid">
            <article class="metric-card">
              <div class="metric-header">
                <span>{{ t("追踪资金总额") }}</span><span
                  class="metric-icon mint"
                  ><Icon name="flow" :size="17"
                /></span>
              </div>
              <strong class="metric-value">{{
                overview ? money(overview.value_usd, true) : "—"
              }}</strong>
              <div class="metric-footer">
                <span>{{ t("观察窗口内累计交易估值") }}</span><span
                  class="metric-accent"
                  >USD</span
                >
              </div>
            </article>
            <article class="metric-card">
              <div class="metric-header">
                <span>{{ t("捕获巨鲸交易") }}</span><span
                  class="metric-icon blue"
                  ><Icon name="pulse" :size="17"
                /></span>
              </div>
              <strong class="metric-value">{{
                (overview?.transactions ?? 0).toLocaleString()
              }}</strong>
              <div class="metric-footer">
                <span>{{ t("去重后入库的链上事件") }}</span><span
                  class="metric-accent blue-text"
                  >EVENTS</span
                >
              </div>
            </article>
            <article class="metric-card">
              <div class="metric-header">
                <span>{{ t("高关注异动") }}</span><span
                  class="metric-icon orange"
                  ><Icon name="pulse" :size="17"
                /></span>
              </div>
              <strong class="metric-value">{{
                (overview?.high_attention ?? 0).toLocaleString()
              }}</strong>
              <div class="metric-footer">
                <span>{{ t("未校准关注评分 ≥ 60") }}</span><span
                  class="metric-accent amber"
                  >{{ t("待研判") }}</span
                >
              </div>
            </article>
            <article class="metric-card">
              <div class="metric-header">
                <span>{{ t("已识别内部调仓") }}</span><span
                  class="metric-icon purple"
                  ><Icon name="wallet" :size="17"
                /></span>
              </div>
              <strong class="metric-value">{{
                (overview?.internal_transactions ?? 0).toLocaleString()
              }}</strong>
              <div class="metric-footer">
                <span>{{ t("资金流统计与默认通知中排除") }}</span><span
                  class="metric-accent violet"
                  >FILTERED</span
                >
              </div>
            </article>
          </div>
          <div class="overview-grid">
            <article class="panel flow-panel">
              <div class="panel-header">
                <div>
                  <h2>
                    {{ t("交易所资金流向") }}
                    <span class="panel-sub-label">EXCHANGE FLOWS</span>
                  </h2>
                  <p>{{ t("主要交易所 · 按小时观察美元流入") }}</p>
                </div>
                <button class="subtle-link" @click="changePage('flows')">
                  {{ t("查看详情") }} <Icon name="arrow" :size="14" />
                </button>
              </div>
              <div class="flow-chart-summary">
                <strong
                  >{{ money(exchangeTotal, true) }}
                  <small>{{ t("观察流入 + 流出") }}</small></strong
                ><span>{{ t("过去") }} {{ period }} {{ t("小时") }}</span>
              </div>
              <Chart
                v-if="flows?.series.length"
                :option="inflowOption"
                :label="t('各交易所逐小时美元流入趋势折线图')"
              />
              <div v-else class="chart-empty">
                <div class="empty-chart-grid">
                  <span></span><span></span><span></span><span></span>
                </div>
                <div class="chart-empty-text">
                  <Icon name="flow" :size="27" /><strong>{{
                    t("等待交易所资金信号")
                  }}</strong
                  ><span>{{
                    t("接入真实交易后，小时级资金流将在这里呈现")
                  }}</span>
                </div>
              </div>
              <div class="chart-legend-foot">
                <span
                  ><i class="legend-dot"></i
                  >{{ t("仅显示实际观察到的数据") }}</span
                ><span>{{ t("同所内部转移已排除") }}</span>
              </div>
            </article>
            <article class="panel asset-panel">
              <div class="panel-header">
                <div>
                  <h2>{{ t("资产分布") }}</h2>
                  <p>{{ t("按交易美元估值统计") }}</p>
                </div>
                <span class="neutral-badge"
                  >{{ overview?.assets.length ?? 0 }} ASSETS</span
                >
              </div>
              <div v-if="overview?.assets.length" class="asset-chart-wrap">
                <Chart
                  :option="distributionOption"
                  :label="t('监控资产转账金额分布环图')"
                />
                <div class="donut-caption">
                  <strong>{{ overview.transactions }}</strong><span
                    >TRANSACTIONS</span
                  >
                </div>
              </div>
              <div v-else class="asset-empty">
                <div class="asset-empty-icon">
                  <Icon name="coin" :size="25" />
                </div>
                <strong>{{ t("等待第一笔真实交易") }}</strong>
                <p>{{ t("你的资产分布，将从这里开始。") }}</p>
              </div>
              <div class="asset-legend">
                <div
                  v-for="asset in overview?.assets.slice(0, 4) ?? []"
                  :key="asset.symbol"
                >
                  <span
                    class="asset-color"
                    :class="asset.symbol.toLowerCase()"
                  ></span
                  ><span>{{ asset.symbol }}</span
                  ><strong>{{ money(asset.value_usd, true) }}</strong>
                </div>
                <p v-if="!overview?.assets.length">
                  BTC · ETH · USDT · USDC · XRP · TRX
                </p>
              </div>
            </article>
          </div>
          <div class="panel transaction-panel">
            <div class="panel-header transaction-heading">
              <div>
                <h2>
                  {{ t("实时巨鲸异动") }}
                  <span class="neutral-badge">LATEST EVENTS</span>
                </h2>
                <p>{{ t("持续采集、去重与入库，保留每笔交易的链上证据。") }}</p>
              </div>
              <div class="panel-actions">
                <label class="search-box"
                  ><Icon name="search" :size="15" /><input
                    v-model="searchFilter"
                    :placeholder="t('搜索钱包或交易哈希')"
                    :aria-label="t('搜索交易')" /></label
                ><select
                  v-model="symbolFilter"
                  class="filter-select"
                  :aria-label="t('筛选币种')"
                >
                  <option value="">{{ t("全部资产") }}</option>
                  <option
                    v-for="asset in [
                      'BTC',
                      'ETH',
                      'USDT',
                      'USDC',
                      'XRP',
                      'TRX',
                    ]"
                    :key="asset"
                    :value="asset"
                  >
                    {{ asset }}
                  </option>
                </select>
              </div>
            </div>
            <TransactionTable
              :items="visibleRows"
              :loading="loading"
              @select="openTransaction"
            /><button
              class="table-view-all"
              @click="changePage('transactions')"
            >
              {{ t("查看全部链上事件") }} <Icon name="arrow" :size="15" />
            </button>
          </div>
          <footer class="page-footer">
            <span
              ><i class="status-dot dot-green"></i> CRYPTO WHALE MONITOR
              <span class="footer-dot">·</span>
              {{
                streamState === "connected"
                  ? t("实时事件通道")
                  : t("15 秒自动刷新")
              }}</span
            ><span>{{ t("关注评分是未校准排序，不代表市场风险概率") }}</span>
          </footer>
        </div>

        <div v-else-if="page === 'transactions'" class="page-container">
          <div class="page-heading">
            <div>
              <span class="eyebrow">LIVE TRANSACTION STREAM</span>
              <h1>
                {{ t("巨鲸实时交易") }}
                <span class="heading-count"
                  >{{ total.toLocaleString() }} {{ t("笔") }}</span
                >
              </h1>
              <p>{{ t("从交易路径到地址归属，以链上记录为依据。") }}</p>
            </div>
            <button class="secondary-button" @click="exportCsv">
              <Icon name="external" :size="15" />{{ t("导出当前页 CSV") }}
            </button>
          </div>
          <div class="toolbar-panel">
            <div class="filter-bar">
              <label
                >{{ t("资产")
                }}<select v-model="symbolFilter">
                  <option value="">{{ t("全部币种") }}</option>
                  <option
                    v-for="asset in [
                      'BTC',
                      'ETH',
                      'USDT',
                      'USDC',
                      'XRP',
                      'TRX',
                    ]"
                    :key="asset"
                  >
                    {{ asset }}
                  </option>
                </select></label
              ><label
                >{{ t("资金方向")
                }}<select v-model="flowFilter">
                  <option value="">{{ t("全部方向") }}</option>
                  <option
                    v-for="key in [
                      'inflow',
                      'outflow',
                      'internal',
                      'exchange_transfer',
                      'transfer',
                      'mint',
                      'burn',
                    ]"
                    :key="key"
                    :value="key"
                  >
                    {{ flowNames[key] }}
                  </option>
                </select></label
              ><label
                >{{ t("最低估值 USD")
                }}<input
                  v-model="minimumUsd"
                  type="number"
                  min="0"
                  :placeholder="t('例如 1000000')" /></label
              ><label class="filter-search"
                >{{ t("搜索当前页")
                }}<input
                  v-model="searchFilter"
                  :placeholder="t('钱包 / 币种 / 哈希 / 地址')" /></label
              ><button
                class="secondary-button filter-reset"
                @click="
                  symbolFilter = '';
                  flowFilter = '';
                  minimumUsd = '';
                  searchFilter = '';
                "
              >
                <Icon name="refresh" :size="14" />{{ t("重置") }}
              </button>
            </div>
          </div>
          <div class="panel transaction-panel">
            <div class="panel-header">
              <div>
                <h2>{{ t("链上事件记录") }}</h2>
                <p>{{ t("倒序排列 · 按数据源报告时间") }}</p>
              </div>
              <span class="live-indicator"
                ><i :class="{ 'is-live': isCollecting }"></i
                >{{ statusLabel }}</span
              >
            </div>
            <TransactionTable
              :items="visibleRows"
              :loading="loading"
              @select="openTransaction"
            />
            <div class="pagination">
              <span
                >{{ t("第") }} {{ pageNumber }} /
                {{ Math.max(1, Math.ceil(total / pageSize)) }} {{ t("页 ·") }}
                {{ total }} {{ t("条") }}</span
              >
              <div>
                <button
                  class="secondary-button"
                  :disabled="pageNumber <= 1"
                  @click="pageNumber--"
                >
                  {{ t("上一页") }}</button><button
                  class="secondary-button"
                  :disabled="pageNumber >= Math.ceil(total / pageSize)"
                  @click="pageNumber++"
                >
                  {{ t("下一页") }}
                </button>
              </div>
            </div>
          </div>
        </div>

        <div v-else-if="page === 'flows'" class="page-container">
          <div class="page-heading">
            <div>
              <span class="eyebrow">CENTRALIZED EXCHANGE FLOWS</span>
              <h1>{{ t("交易所资金流向") }}</h1>
              <p>
                {{
                  t(
                    "只有明确的地址归属进入统计。同一交易所内部调仓单独识别并排除。",
                  )
                }}
              </p>
            </div>
          </div>
          <div class="exchange-metrics">
            <article
              v-for="exchange in flows?.exchanges ?? []"
              :key="exchange.exchange"
              class="metric-card exchange-metric"
            >
              <div class="metric-header">
                <span>{{ exchange.exchange }}</span><span
                  class="exchange-dot"
                  :class="exchange.exchange.toLowerCase()"
                ></span>
              </div>
              <strong class="metric-value small-metric">{{
                money(exchange.inflow_usd, true)
              }}</strong>
              <div class="metric-footer">
                {{ t("观察流入") }}
                <span>{{ exchange.count }} {{ t("笔参与事件") }}</span>
              </div>
              <div class="exchange-outflow">
                {{ t("流出") }}
                <strong>{{ money(exchange.outflow_usd, true) }}</strong>
              </div>
              <div
                class="exchange-net"
                :class="
                  Number(exchange.net_usd) >= 0
                    ? 'net-positive'
                    : 'net-negative'
                "
              >
                <span>{{ t("净流量") }}</span><strong
                  >{{ Number(exchange.net_usd) >= 0 ? "+" : "−"
                  }}{{
                    money(Math.abs(Number(exchange.net_usd)), true)
                  }}</strong
                >
              </div>
            </article>
          </div>
          <div class="overview-grid">
            <article class="panel flow-panel">
              <div class="panel-header">
                <div>
                  <h2>{{ t("小时级交易所流入") }}</h2>
                  <p>{{ t("无采集数据的小时保留缺口，不自动插值") }}</p>
                </div>
                <span class="neutral-badge"
                  >{{ flows?.series.length ?? 0 }} {{ t("数据点") }}</span
                >
              </div>
              <Chart
                v-if="flows?.series.length"
                :option="inflowOption"
                :label="t('交易所逐小时流入比较图')"
              />
              <div v-else class="chart-empty">
                <div class="chart-empty-text">
                  <Icon name="flow" :size="27" /><strong>{{
                    t("等待真实资金流事件")
                  }}</strong>
                </div>
              </div>
              <div class="coverage-note">
                {{
                  t("交易所间转账计入双方；流入不等于已卖出，流出不等于买入。")
                }}
              </div>
            </article>
            <article class="panel">
              <div class="panel-header">
                <div>
                  <h2>{{ t("币种资金统计") }}</h2>
                  <p>{{ t("按交易所与币种拆分原币数量") }}</p>
                </div>
              </div>
              <div class="flow-asset-list">
                <div
                  v-for="asset in flows?.assets.slice(0, 18) ?? []"
                  :key="asset.exchange + asset.symbol"
                  class="flow-asset-row"
                >
                  <span
                    class="asset-icon mini-asset"
                    :class="asset.symbol.toLowerCase()"
                    >{{ asset.symbol[0] }}</span><span
                    ><strong>{{ asset.symbol }}</strong
                    ><small>{{ asset.exchange }}</small></span
                  ><span
                    >{{ t("入") }} {{ quantity(asset.inflow)
                    }}<small
                      >{{ t("出") }} {{ quantity(asset.outflow) }}</small
                    ></span
                  >
                </div>
                <p v-if="!flows?.assets.length" class="empty-inline">
                  {{ t("暂无足以归因至交易所的真实数据。") }}
                </p>
              </div>
            </article>
          </div>
          <div class="coverage-note">
            <Icon name="shield" :size="15" /><span>{{
              t("观察统计只覆盖订阅捕获的交易，不能视为完整交易所净流入。")
            }}</span>
          </div>
        </div>

        <div v-else-if="page === 'addresses'" class="page-container">
          <div class="page-heading">
            <div>
              <span class="eyebrow">TRACKED ADDRESS INTELLIGENCE</span>
              <h1>{{ t("巨鲸地址追踪") }}</h1>
              <p>
                {{
                  t("保留地址事件历史、带时间的余额快照与可验证的交易关系。")
                }}
              </p>
            </div>
            <span class="neutral-badge"
              >{{ watches.length }} {{ t("个观察地址") }}</span
            >
          </div>
          <div class="address-layout">
            <div class="address-main">
              <div class="panel">
                <div class="panel-header">
                  <div>
                    <h2>{{ t("重点关注地址") }}</h2>
                    <p>{{ t("仅当地址出现在已捕获交易中才会触发观察提醒") }}</p>
                  </div>
                </div>
                <div class="address-list">
                  <article
                    v-for="watch in watches"
                    :key="watch.id"
                    class="address-row"
                  >
                    <span class="watch-icon"
                      ><Icon name="wallet" :size="17"
                    /></span>
                    <div class="watch-info">
                      <strong>{{ watch.label }}</strong><code>{{
                        watch.address
                      }}</code>
                    </div>
                    <span class="network-tag">{{
                      watch.blockchain
                    }}</span><button
                      class="subtle-link"
                      @click="inspectAddress(watch)"
                    >
                      {{ t("查看历史") }}
                      <Icon name="arrow" :size="13" /></button
                    ><button
                      class="icon-button danger-icon"
                      :aria-label="t('移除 ') + watch.label"
                      @click="removeWatch(watch)"
                    >
                      <Icon name="close" :size="15" />
                    </button>
                  </article>
                  <div v-if="!watches.length" class="empty-state compact">
                    <Icon name="wallet" :size="30" /><strong>{{
                      t("添加你的第一个观察地址")
                    }}</strong>
                    <p>{{ t("追踪公开地址，让关键资金流动不再被错过。") }}</p>
                  </div>
                </div>
                <div v-if="history" class="watch-history">
                  <div class="panel-header">
                    <div>
                      <h2>{{ history.watch.label }} {{ t("· 观察历史") }}</h2>
                      <p>
                        {{ t("最多近 500 条地址参与记录，不是完整链上账本") }}
                      </p>
                    </div>
                    <button
                      class="icon-button"
                      :aria-label="t('关闭地址历史')"
                      @click="
                        history = null;
                        graph = null;
                      "
                    >
                      <Icon name="close" :size="16" />
                    </button>
                  </div>
                  <div class="portfolio-cards">
                    <article
                      v-for="asset in history.assets"
                      :key="asset.symbol"
                      class="portfolio-card"
                    >
                      <span>{{ asset.symbol }} {{ t("· 观察流入") }}</span
                      ><strong>{{ quantity(asset.observed_in) }}</strong
                      ><small
                        >{{ t("观察流出") }} {{ quantity(asset.observed_out) }}
                        {{ t("· 净变化") }}
                        {{ quantity(asset.observed_delta) }}</small
                      ><small v-if="asset.reported_balance !== null"
                        >{{ t("报告余额") }}
                        {{ quantity(asset.reported_balance) }} ·
                        {{
                          asset.balance_at ? localTime(asset.balance_at) : ""
                        }}</small
                      ><small v-else>{{ t("尚无数据源余额快照") }}</small>
                    </article>
                  </div>
                  <Chart
                    v-if="graph?.nodes.length"
                    :option="graphOption"
                    :label="t('观察地址实际参与交易的资金关系图')"
                  />
                  <div class="coverage-note">
                    {{ t("地址 → 交易 → 地址。多输入交易不推断逐对资金关系。")
                    }}{{
                      graph?.truncated ? t("部分大交易节点已限制展示。") : ""
                    }}
                  </div>
                  <div class="mini-transaction-list">
                    <button
                      v-for="tx in history.transactions"
                      :key="tx.id"
                      @click="openTransaction(tx)"
                    >
                      <span>{{ tx.symbol }}</span><strong>{{
                        quantity(tx.amount)
                      }}</strong
                      ><small>{{ localTime(tx.timestamp) }}</small
                      ><Icon name="chevron" :size="14" />
                    </button>
                  </div>
                  <p v-if="!history.transactions.length" class="empty-inline">
                    {{ t("该地址尚未出现在已采集事件中。") }}
                  </p>
                </div>
              </div>
            </div>
            <form class="panel add-address-card" @submit.prevent="saveWatch">
              <div class="panel-header">
                <div>
                  <h2>{{ t("添加观察地址") }}</h2>
                  <p>{{ t("真实地址，持续观察") }}</p>
                </div>
                <span class="metric-icon mint"
                  ><Icon name="plus" :size="16"
                /></span>
              </div>
              <label
                >{{ t("网络")
                }}<select name="blockchain" required>
                  <option
                    v-for="chain in [
                      'bitcoin',
                      'ethereum',
                      'tron',
                      'ripple',
                      'solana',
                      'arbitrum',
                      'optimism',
                      'polygon',
                      'base',
                    ]"
                    :key="chain"
                  >
                    {{ chain }}
                  </option>
                </select></label
              ><label
                >{{ t("钱包公开地址")
                }}<input
                  name="address"
                  required
                  minlength="8"
                  maxlength="200"
                  :placeholder="t('公开的链上地址')" /></label
              ><label
                >{{ t("备注名称")
                }}<input
                  name="label"
                  required
                  maxlength="100"
                  :placeholder="t('例如：长期持币钱包')" /></label
              ><label
                >{{ t("观察休眠阈值（天）")
                }}<input
                  name="dormant_days"
                  type="number"
                  min="1"
                  max="10000"
                  value="180" /></label
              ><button class="primary-button full-button" type="submit">
                <Icon name="plus" :size="16" />{{ t("添加地址并提醒") }}
              </button>
              <div class="privacy-callout">
                <Icon name="shield" :size="15" /><span>{{
                  t(
                    "休眠只按已采集历史判断。没有前次观察的地址，不会声称已长期休眠。",
                  )
                }}</span>
              </div>
            </form>
          </div>
          <div class="panel labels-panel">
            <div class="panel-header">
              <div>
                <h2>{{ t("维护机构地址标签") }}</h2>
                <p>
                  {{ t("自定义标签用于新交易分析，不会自动改写历史归属。") }}
                </p>
              </div>
              <span class="neutral-badge"
                >{{ labels.length }} {{ t("个标签") }}</span
              >
            </div>
            <form class="inline-form" @submit.prevent="saveLabel">
              <label
                >{{ t("链")
                }}<select name="blockchain">
                  <option
                    v-for="chain in [
                      'ethereum',
                      'bitcoin',
                      'tron',
                      'ripple',
                      'solana',
                      'arbitrum',
                      'base',
                    ]"
                    :key="chain"
                  >
                    {{ chain }}
                  </option>
                </select></label
              ><label
                >{{ t("地址")
                }}<input
                  name="address"
                  minlength="8"
                  maxlength="200"
                  required
                  :placeholder="t('可验证的公开地址')" /></label
              ><label
                >{{ t("所属机构")
                }}<input
                  name="owner"
                  maxlength="100"
                  required
                  :placeholder="t('交易所 / Treasury')" /></label
              ><label
                >{{ t("交易所")
                }}<select name="exchange">
                  <option value="">{{ t("其他机构") }}</option>
                  <option
                    v-for="exchange in [
                      'Binance',
                      'Coinbase',
                      'OKX',
                      'Kraken',
                      'Bitfinex',
                    ]"
                    :key="exchange"
                  >
                    {{ exchange }}
                  </option>
                </select></label
              ><button class="primary-button" type="submit">
                {{ t("保存标签") }}
              </button>
            </form>
            <div v-if="labels.length" class="label-chips">
              <span v-for="label in labels" :key="label.id" class="label-chip"
                ><strong>{{ label.owner }}</strong
                ><small
                  >{{ label.blockchain }} ·
                  {{ label.address.slice(0, 10) }}…</small
                ><button
                  :aria-label="t('删除 ') + label.owner + t(' 标签')"
                  @click="removeLabel(label)"
                >
                  <Icon name="close" :size="13" /></button
              ></span>
            </div>
          </div>
        </div>

        <div v-else-if="page === 'stablecoins'" class="page-container">
          <div class="page-heading">
            <div>
              <span class="eyebrow">STABLECOIN SUPPLY WATCH</span>
              <h1>{{ t("稳定币监控") }}</h1>
              <p>
                {{
                  t(
                    "分链观察 USDT、USDC 的铸造、销毁与转账，不把跨链共现当作已确认桥接。",
                  )
                }}
              </p>
            </div>
            <span class="neutral-badge">USDT + USDC</span>
          </div>
          <div class="metric-grid">
            <article
              v-for="symbol in ['USDT', 'USDC']"
              :key="symbol"
              class="metric-card"
            >
              <div class="metric-header">
                <span>{{ symbol }} {{ t("观察事件") }}</span
                ><span
                  class="asset-icon mini-asset"
                  :class="symbol.toLowerCase()"
                  >{{ symbol[0] }}</span
                >
              </div>
              <strong class="metric-value">{{
                stablecoins?.by_chain
                  .filter((item) => item.symbol === symbol)
                  .reduce((sum, item) => sum + item.count, 0) ?? 0
              }}</strong>
              <div class="metric-footer">
                {{ symbol === "USDT" ? "Tether" : "Circle" }}
                {{ t("· 按网络识别") }}
              </div>
            </article>
            <article class="metric-card">
              <div class="metric-header">
                <span>{{ t("观察铸造估值") }}</span><span
                  class="metric-icon mint"
                  ><Icon name="plus" :size="17"
                /></span>
              </div>
              <strong class="metric-value">{{
                money(
                  stablecoins?.by_chain
                    .filter((item) => item.type === "mint")
                    .reduce((sum, item) => sum + Number(item.value_usd), 0) ??
                    0,
                  true,
                )
              }}</strong>
              <div class="metric-footer">{{ t("已捕获的 Mint 事件累计") }}</div>
            </article>
            <article class="metric-card">
              <div class="metric-header">
                <span>{{ t("观察销毁估值") }}</span><span
                  class="metric-icon orange"
                  ><Icon name="coin" :size="17"
                /></span>
              </div>
              <strong class="metric-value">{{
                money(
                  stablecoins?.by_chain
                    .filter((item) => item.type === "burn")
                    .reduce((sum, item) => sum + Number(item.value_usd), 0) ??
                    0,
                  true,
                )
              }}</strong>
              <div class="metric-footer">{{ t("已捕获的 Burn 事件累计") }}</div>
            </article>
          </div>
          <div class="panel">
            <div class="panel-header">
              <div>
                <h2>{{ t("稳定币分链事件统计") }}</h2>
                <p>
                  {{
                    t(
                      "区分发行与销毁；查看单笔事件请前往实时交易筛选 USDT / USDC",
                    )
                  }}
                </p>
              </div>
            </div>
            <div class="table-scroll">
              <table class="transaction-table">
                <thead>
                  <tr>
                    <th>{{ t("资产") }}</th>
                    <th>{{ t("网络") }}</th>
                    <th>{{ t("事件类型") }}</th>
                    <th>{{ t("原币数量") }}</th>
                    <th>{{ t("估算价值") }}</th>
                    <th>{{ t("事件数") }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr
                    v-for="event in stablecoins?.by_chain ?? []"
                    :key="event.symbol + event.blockchain + event.type"
                  >
                    <td>
                      <strong>{{ event.symbol }}</strong>
                    </td>
                    <td>
                      <span class="network-tag">{{ event.blockchain }}</span>
                    </td>
                    <td>
                      <span class="tag" :class="event.type">{{
                        flowNames[event.type] || event.type
                      }}</span>
                    </td>
                    <td class="mono">{{ quantity(event.amount) }}</td>
                    <td class="mono">{{ money(event.value_usd) }}</td>
                    <td>{{ event.count }}</td>
                  </tr>
                  <tr v-if="!stablecoins?.by_chain.length">
                    <td colspan="6">
                      <div class="empty-state compact">
                        <Icon name="coin" :size="29" /><strong>{{
                          t("等待稳定币资金信号")
                        }}</strong>
                        <p>
                          {{ t("铸造、销毁和大额转账将在这里按网络汇总。") }}
                        </p>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div class="coverage-note">
              <Icon name="shield" :size="15" />{{
                t(
                  "采集告警无法代表全网供给；Treasury 铸造也不等于相同数量已流入市场。",
                )
              }}
            </div>
          </div>
        </div>

        <div v-else-if="page === 'rules'" class="page-container">
          <div class="page-heading">
            <div>
              <span class="eyebrow">RULE-BASED SIGNAL FILTERING</span>
              <h1>{{ t("自定义告警规则") }}</h1>
              <p>
                {{
                  t(
                    "用明确条件定义值得关注的交易。同一事件匹配多条规则，也只生成一条通知。",
                  )
                }}
              </p>
            </div>
            <span class="neutral-badge"
              >{{ rules.filter((rule) => rule.enabled).length }}
              {{ t("条启用") }}</span
            >
          </div>
          <div class="rule-layout">
            <section class="rule-preset-panel panel">
              <div class="panel-header">
                <div>
                  <h2>{{ t("从实用规则开始") }}</h2>
                  <p>{{ t("点击即可启用；上游订阅过滤仍决定覆盖范围。") }}</p>
                </div>
              </div>
              <div class="rule-presets">
                <button
                  v-for="preset in rulePresets"
                  :key="preset.rule.name"
                  class="rule-preset"
                  :disabled="
                    presetBusy ||
                    rules.some((rule) => rule.name === preset.rule.name)
                  "
                  @click="addPreset(preset)"
                >
                  <Icon name="plus" :size="17" /><span
                    ><strong>{{ t(preset.title) }}</strong
                    ><small>{{ t(preset.description) }}</small></span
                  >
                </button>
              </div>
            </section>
            <form class="panel add-rule-card" @submit.prevent="createRule">
              <div class="panel-header">
                <div>
                  <h2>{{ t("创建过滤规则") }}</h2>
                  <p>{{ t("条件同时满足；多个规则间为“或”关系") }}</p>
                </div>
                <Icon name="sliders" :size="19" />
              </div>
              <label
                >{{ t("规则名称")
                }}<input
                  name="name"
                  maxlength="100"
                  required
                  :placeholder="t('例如：BTC 交易所大额流入')"
              /></label>
              <div class="form-two-column">
                <label
                  >{{ t("最低美元估值")
                  }}<input
                    name="min_usd"
                    type="number"
                    min="0"
                    step="any"
                    placeholder="1000000" /></label
                ><label
                  >{{ t("最低原币数量")
                  }}<input
                    name="min_amount"
                    type="number"
                    min="0"
                    step="any"
                    :placeholder="t('留空则不限')"
                /></label>
              </div>
              <fieldset>
                <legend>
                  {{ t("资产") }}
                  <span class="field-hint">{{ t("数量门槛需只选一种") }}</span>
                </legend>
                <div class="checkbox-grid">
                  <label
                    v-for="asset in [
                      'BTC',
                      'ETH',
                      'USDT',
                      'USDC',
                      'XRP',
                      'TRX',
                    ]"
                    :key="asset"
                    ><input name="symbols" type="checkbox" :value="asset" />{{
                      asset
                    }}</label
                  >
                </div>
              </fieldset>
              <fieldset>
                <legend>
                  {{ t("交易类型") }}
                  <span class="field-hint">{{ t("留空则不限") }}</span>
                </legend>
                <div class="checkbox-grid">
                  <label
                    v-for="type in ['transfer', 'mint', 'burn']"
                    :key="type"
                    ><input name="types" type="checkbox" :value="type" />{{
                      type
                    }}</label
                  >
                </div>
              </fieldset>
              <label
                >{{ t("资金方向")
                }}<select name="flow">
                  <option value="">{{ t("全部非内部流向") }}</option>
                  <option
                    v-for="flow in [
                      'inflow',
                      'outflow',
                      'exchange_transfer',
                      'mint',
                      'burn',
                    ]"
                    :key="flow"
                    :value="flow"
                  >
                    {{ flowNames[flow] }}
                  </option>
                </select></label
              >
              <fieldset>
                <legend>
                  {{ t("交易所") }}
                  <span class="field-hint">{{ t("留空则不限") }}</span>
                </legend>
                <div class="checkbox-grid">
                  <label
                    v-for="exchange in [
                      'Binance',
                      'Coinbase',
                      'OKX',
                      'Kraken',
                      'Bitfinex',
                    ]"
                    :key="exchange"
                    ><input
                      name="exchanges"
                      type="checkbox"
                      :value="exchange"
                    />{{ exchange }}</label
                  >
                </div>
              </fieldset>
              <label
                >{{ t("最低关注评分")
                }}<input
                  name="min_score"
                  type="number"
                  min="0"
                  max="100"
                  value="0" /></label
              ><label class="check-label"
                ><input name="notify" type="checkbox" checked />{{
                  t("匹配后通过 Telegram 通知")
                }}</label
              ><button class="primary-button full-button" type="submit">
                <Icon name="plus" :size="15" />{{ t("创建并启用规则") }}
              </button>
            </form>
            <section class="rule-list-panel">
              <div class="panel-header">
                <div>
                  <h2>{{ t("你的告警规则") }}</h2>
                  <p>{{ t("首次部署预置常见的金额与币种门槛") }}</p>
                </div>
                <span class="neutral-badge">{{ rules.length }} RULES</span>
              </div>
              <article v-for="rule in rules" :key="rule.id" class="rule-row">
                <span
                  class="rule-icon"
                  :class="{ 'rule-enabled': rule.enabled }"
                  ><Icon name="sliders" :size="17"
                /></span>
                <div class="rule-row-main">
                  <div class="rule-row-title">
                    <strong>{{ rule.name }}</strong><span
                      v-if="rule.notify"
                      class="notify-chip"
                      ><Icon name="bell" :size="12" />Telegram</span
                    >
                  </div>
                  <div class="rule-detail-chips">
                    <span v-if="rule.min_usd">≥ {{ money(rule.min_usd) }}</span
                    ><span v-if="rule.min_amount"
                      >≥ {{ quantity(rule.min_amount) }}
                      {{ rule.symbols[0] }}</span
                    ><span v-for="asset in rule.symbols" :key="asset">{{
                      asset
                    }}</span
                    ><span v-for="flow in rule.flows" :key="flow">{{
                      flowNames[flow]
                    }}</span
                    ><span v-for="exchange in rule.exchanges" :key="exchange">{{
                      exchange
                    }}</span
                    ><span v-if="rule.min_score"
                      >{{ t("评分 ≥") }} {{ rule.min_score }}</span
                    >
                  </div>
                </div>
                <div class="rule-controls">
                  <input
                    :checked="rule.enabled"
                    type="checkbox"
                    role="switch"
                    :aria-label="t('启用 ') + rule.name"
                    @change="
                      setRule(rule, ($event.target as HTMLInputElement).checked)
                    "
                  /><button
                    class="icon-button danger-icon"
                    :aria-label="t('删除规则 ') + rule.name"
                    @click="deleteRule(rule)"
                  >
                    <Icon name="close" :size="15" />
                  </button>
                </div>
              </article>
              <div v-if="!rules.length" class="empty-state compact">
                <Icon name="sliders" :size="30" /><strong>{{
                  t("创建你的第一条规则")
                }}</strong>
              </div>
              <div class="rule-contract">
                <Icon name="shield" :size="17" /><span>{{
                  t(
                    "规则只控制通知；已采集事件均会保留。上游订阅门槛仍决定能收到哪些交易。",
                  )
                }}</span>
              </div>
            </section>
          </div>
        </div>

        <div v-else-if="page === 'notifications'" class="page-container">
          <div class="page-heading">
            <div>
              <span class="eyebrow">DURABLE TELEGRAM DELIVERY</span>
              <h1>{{ t("通知投递") }}</h1>
              <p>
                {{
                  t(
                    "通知与交易在同一个数据库事务中入库，支持重试、租约恢复和死信重投。",
                  )
                }}
              </p>
            </div>
            <span class="neutral-badge">{{
              status?.telegram_enabled && status.telegram_configured
                ? t("TELEGRAM 已配置")
                : t("TELEGRAM 待配置")
            }}</span>
          </div>
          <div class="metric-grid">
            <article
              v-for="state in ['sent', 'pending', 'retry', 'dead']"
              :key="state"
              class="metric-card"
            >
              <div class="metric-header">
                <span>{{ stateNames[state] }}</span><span
                  class="metric-icon"
                  :class="
                    state === 'sent'
                      ? 'mint'
                      : state === 'dead'
                        ? 'orange'
                        : 'blue'
                  "
                  ><Icon name="bell" :size="16"
                /></span>
              </div>
              <strong class="metric-value">{{
                overview?.notifications[state] ?? 0
              }}</strong>
              <div class="metric-footer">{{ t("持久化队列 · 所有历史") }}</div>
            </article>
          </div>
          <div class="panel">
            <div class="panel-header">
              <div>
                <h2>{{ t("近期消息记录") }}</h2>
                <p>
                  {{ t("成功状态表示 Telegram API 确认接收，并非收件人已读") }}
                </p>
              </div>
              <button class="subtle-link" @click="changePage('settings')">
                {{ t("配置 Telegram") }} <Icon name="arrow" :size="14" />
              </button>
            </div>
            <div class="table-scroll">
              <table class="transaction-table">
                <thead>
                  <tr>
                    <th>{{ t("创建时间") }}</th>
                    <th>{{ t("关联事件") }}</th>
                    <th>{{ t("投递状态") }}</th>
                    <th>{{ t("尝试次数") }}</th>
                    <th>{{ t("错误 / 消息 ID") }}</th>
                    <th>{{ t("操作") }}</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="item in notifications" :key="item.id">
                    <td class="mono">{{ localTime(item.created_at) }}</td>
                    <td>
                      <code>{{ item.transaction_id.slice(0, 12) }}…</code>
                    </td>
                    <td>
                      <span
                        class="tag"
                        :class="
                          item.status === 'sent'
                            ? 'inflow'
                            : item.status === 'dead'
                              ? 'burn'
                              : 'transfer'
                        "
                        >{{ stateNames[item.status] }}</span
                      >
                    </td>
                    <td>{{ item.attempts }}</td>
                    <td>
                      <code>{{
                        item.last_error || item.message_id || "—"
                      }}</code>
                    </td>
                    <td>
                      <button
                        v-if="item.status === 'dead'"
                        class="text-button"
                        @click="retry(item.id)"
                      >
                        {{ t("重新投递") }}
                      </button>
                    </td>
                  </tr>
                  <tr v-if="!notifications.length">
                    <td colspan="6">
                      <div class="empty-state compact">
                        <Icon name="bell" :size="29" /><strong>{{
                          t("通知队列为空")
                        }}</strong>
                        <p>
                          {{
                            t(
                              "配置机器人、启用通知后，后续命中规则的事件将自动入队。",
                            )
                          }}
                        </p>
                      </div>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
          <div class="coverage-note">
            <Icon name="shield" :size="15" /><span>{{
              t(
                "Telegram 不支持幂等请求。如果发送成功后进程恰好中断，恢复重试仍可能重复；通知中保留事件 ID 供识别。",
              )
            }}</span>
          </div>
        </div>

        <div v-else-if="page === 'settings'" class="page-container">
          <div class="page-heading">
            <div>
              <span class="eyebrow">SELF-HOSTED DATA CONTROL</span>
              <h1>{{ t("系统状态") }}</h1>
              <p>{{ t("让每一条信号的来源、覆盖范围与投递过程都可观察。") }}</p>
            </div>
            <button class="secondary-button" @click="reload">
              <Icon name="refresh" :size="15" />{{ t("检查状态") }}
            </button>
          </div>
          <section class="panel">
            <div class="panel-header">
              <div>
                <h2>{{ t("采集器健康") }}</h2>
                <p>{{ t("真实后台心跳 · 数据库持久化状态") }}</p>
              </div>
              <span class="live-indicator"
                ><i :class="{ 'is-live': isCollecting }"></i
                >{{ statusLabel }}</span
              >
            </div>
            <div class="health-grid">
              <article>
                <span>{{ t("官方 WebSocket") }}</span><strong>{{
                  status?.api_key_configured
                    ? t("API 密钥已配置")
                    : t("等待配置 API 密钥")
                }}</strong>
              </article>
              <article>
                <span>{{ t("监控资产") }}</span><strong>{{
                  status?.collection.symbols.join(", ")
                }}</strong>
              </article>
              <article>
                <span>{{ t("上游最小金额") }}</span><strong>{{
                  status ? money(status.collection.min_value_usd) : "—"
                }}</strong>
              </article>
              <article>
                <span>{{ t("预期套餐每小时上限") }}</span><strong
                  >{{ status?.collection.hourly_alert_limit }}
                  {{ t("条 / 小时") }}</strong
                >
              </article>
              <article>
                <span>{{ t("重放覆盖窗口") }}</span><strong
                  >{{ (status?.collection.replay_window_seconds ?? 0) / 60 }}
                  {{ t("分钟") }}</strong
                >
              </article>
              <article>
                <span>{{ t("数据覆盖") }}</span><strong>{{
                  t("订阅告警 · 非完整账本")
                }}</strong>
              </article>
              <article>
                <span>{{ t("通知器") }}</span><strong>{{
                  stateNames[status?.states.notifier?.status || "not_started"]
                }}</strong>
              </article>
              <article>
                <span>{{ t("校验拒绝事件") }}</span><strong
                  >{{ status?.rejected_events ?? 0 }} {{ t("条") }}</strong
                >
              </article>
            </div>
          </section>
          <section v-if="status?.gaps.length" class="panel settings-section">
            <div class="panel-header">
              <div>
                <h2>{{ t("数据缺口记录") }}</h2>
                <p>{{ t("超过数据源重放窗口的离线时段") }}</p>
              </div>
            </div>
            <div v-for="gap in status.gaps" :key="gap.id" class="gap-row">
              <i class="status-dot dot-amber"></i>
              <div>
                <strong
                  >{{ localTime(gap.start) }} — {{ localTime(gap.end) }}</strong
                ><small>{{ gap.reason }}</small>
              </div>
            </div>
          </section>
          <section class="panel settings-section">
            <div class="panel-header">
              <div>
                <h2>{{ t("连接真实数据源") }}</h2>
                <p>
                  {{
                    t(
                      "在服务器 .env 中配置，随后重建 worker；凭证不会经 API 返回。",
                    )
                  }}
                </p>
              </div>
              <Icon name="shield" :size="19" />
            </div>
            <div class="configuration-steps">
              <article>
                <span>01</span>
                <div>
                  <h3>{{ t("配置 Whale Alert") }}</h3>
                  <p>
                    {{ t("在官方开发者控制台创建 API Key，填入") }}
                    <code>WHALE_ALERT_API_KEY</code
                    >{{
                      t(
                        "。Developer 套餐仅供个人使用，数据再分发请确认供应商授权。",
                      )
                    }}
                  </p>
                </div>
              </article>
              <article>
                <span>02</span>
                <div>
                  <h3>{{ t("配置 Telegram Bot") }}</h3>
                  <p>
                    {{ t("创建自己的机器人，填入") }}
                    <code>TELEGRAM_BOT_TOKEN</code>、<code
                      >TELEGRAM_CHAT_ID</code
                    >{{ t("，并设置") }} <code>TELEGRAM_ENABLED=true</code>。
                  </p>
                </div>
              </article>
              <article>
                <span>03</span>
                <div>
                  <h3>{{ t("应用并检查配置") }}</h3>
                  <p>
                    {{ t("运行") }}
                    <code>docker compose up -d --force-recreate api worker</code
                    >{{
                      t(
                        "，检查采集心跳、规则和通知状态。密钥只保留在你自己的部署中。",
                      )
                    }}
                  </p>
                </div>
              </article>
            </div>
          </section>
          <section class="panel settings-section">
            <div class="panel-header">
              <div>
                <h2>{{ t("运行组件") }}</h2>
                <p>{{ t("前后端分离 · Docker Compose") }}</p>
              </div>
              <span class="neutral-badge">v0.2.0</span>
            </div>
            <div class="stack-grid">
              <article
                v-for="service in [
                  { name: 'web', description: 'Vue 3 · TypeScript · ECharts' },
                  {
                    name: 'api',
                    description: t('FastAPI · API 鉴权与历史查询'),
                  },
                  {
                    name: 'worker',
                    description: t('官方 WebSocket · Telegram 可靠投递'),
                  },
                  {
                    name: 'db',
                    description: t('PostgreSQL · 事务、规则与通知队列'),
                  },
                  {
                    name: 'redis',
                    description: t('实时事件分发；不可用时自动轮询'),
                  },
                  {
                    name: 'migrate',
                    description: t('Alembic · 启动前数据库版本迁移'),
                  },
                ]"
                :key="service.name"
              >
                <Icon name="grid" :size="17" />
                <div>
                  <strong>{{ service.name }}</strong><small>{{
                    service.description
                  }}</small>
                </div>
              </article>
            </div>
          </section>
          <footer class="page-footer">
            <span>{{ t("MIT 开源软件 · 无内置数据与 API 凭证") }}</span><span>{{
              t("远程访问请配置自己的 HTTPS 反向代理")
            }}</span>
          </footer>
        </div>
      </template>
    </main>

    <div v-if="selected" class="modal-backdrop" @click.self="selected = null">
      <section
        class="transaction-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="transaction-title"
      >
        <div class="panel-header">
          <div>
            <span class="eyebrow">ON-CHAIN TRANSACTION</span>
            <h2 id="transaction-title">
              {{ selected.symbol }} · {{ flowNames[selected.flow] }}
            </h2>
          </div>
          <button
            class="icon-button"
            :aria-label="t('关闭详情')"
            @click="selected = null"
          >
            <Icon name="close" :size="18" />
          </button>
        </div>
        <div class="detail-value">
          <strong>{{ quantity(selected.amount) }} {{ selected.symbol }}</strong
          ><span>{{ money(selected.value_usd) }}</span>
        </div>
        <div class="detail-fields">
          <div>
            <span>{{ t("网络") }}</span><strong>{{
              selected.blockchain
            }}</strong>
          </div>
          <div>
            <span>{{ t("交易类型") }}</span><strong>{{
              selected.tx_type
            }}</strong>
          </div>
          <div>
            <span>{{ t("发送方") }}</span><strong>{{
              selected.from_owner
            }}</strong>
          </div>
          <div>
            <span>{{ t("接收方") }}</span><strong>{{
              selected.to_owner
            }}</strong>
          </div>
          <div>
            <span>{{ t("交易时间 · 本地") }}</span><strong>{{
              localTime(selected.timestamp)
            }}</strong>
          </div>
          <div>
            <span>{{ t("关注评分") }}</span><strong
              >{{ selected.attention_score }} / 100</strong
            >
          </div>
          <div class="detail-hash">
            <span>{{ t("交易哈希") }}</span><code>{{ selected.tx_hash }}</code>
          </div>
        </div>
        <div class="score-explanation">
          <Icon name="pulse" :size="18" />
          <div>
            <strong
              >{{ t("可解释的关注评分 ·") }}
              {{ selected.score_details.model }}</strong
            >
            <div class="score-components">
              <span
                v-for="(value, key) in selected.score_details.components"
                :key="key"
                >{{ key }} <b>+{{ value }}</b></span
              >
            </div>
            <small
              >{{ t("历史样本") }} {{ selected.score_details.history_samples }}
              {{ t("· 未校准启发式排序，不代表市场风险概率") }}</small
            >
          </div>
        </div>
        <div class="detail-addresses">
          <article
            v-for="address in selected.addresses.slice(0, 20)"
            :key="address.address + address.side"
            class="address-detail-row"
          >
            <span
              class="tag"
              :class="address.side === 'in' ? 'inflow' : 'outflow'"
              >{{
                address.side === "in" ? t("发送输入") : t("接收输出")
              }}</span><code>{{ address.address }}</code
            ><span>{{ quantity(address.amount) }} {{ selected.symbol }}</span
            ><small v-if="address.balance !== null"
              >{{ t("报告余额") }} {{ quantity(address.balance) }}</small
            ><small>{{ address.owner }}</small>
          </article>
          <p v-if="!selected.addresses.length" class="empty-inline">
            {{ t("此事件未提供完整输入输出地址，不能推断双方地址。") }}
          </p>
        </div>
        <div class="detail-modal-footer">
          <span>{{ t("来源") }} {{ selected.source }}</span
          ><a
            v-if="selected.explorer_url"
            class="primary-button"
            :href="selected.explorer_url"
            target="_blank"
            rel="noreferrer"
            >{{ t("区块浏览器") }} <Icon name="external" :size="14"
          /></a>
        </div>
      </section>
    </div>
  </div>
</template>
