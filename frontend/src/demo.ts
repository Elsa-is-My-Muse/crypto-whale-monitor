/** Browser-only synthetic sandbox. Never contacts a provider, API or messenger. */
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

const anchor = Date.now();
const exchanges = ["Binance", "Coinbase", "OKX", "Kraken", "Bitfinex"];
const samples = [
  [
    "BTC",
    "bitcoin",
    "2500",
    "140000000",
    "Unknown Wallet",
    "Binance",
    "transfer",
  ],
  [
    "ETH",
    "ethereum",
    "12500",
    "25000000",
    "Coinbase",
    "Unknown Wallet",
    "transfer",
  ],
  [
    "USDT",
    "tron",
    "120000000",
    "120000000",
    "Tether Treasury",
    "Binance",
    "transfer",
  ],
  [
    "USDC",
    "ethereum",
    "200000000",
    "200000000",
    "Circle Treasury",
    "Unknown Wallet",
    "mint",
  ],
  ["BTC", "bitcoin", "3000", "168000000", "Binance", "Binance", "transfer"],
  [
    "XRP",
    "ripple",
    "25000000",
    "12500000",
    "Unknown Wallet",
    "Kraken",
    "transfer",
  ],
  [
    "USDT",
    "tron",
    "80000000",
    "80000000",
    "Unknown Wallet",
    "Tether Treasury",
    "burn",
  ],
  ["TRX", "tron", "500000000", "75000000", "OKX", "Unknown Wallet", "transfer"],
  ["ETH", "ethereum", "42000", "84000000", "Kraken", "Coinbase", "transfer"],
  [
    "USDC",
    "ethereum",
    "35000000",
    "35000000",
    "Unknown Wallet",
    "Bitfinex",
    "transfer",
  ],
];
function buildTransaction(index: number): Transaction {
  const [symbol, blockchain, amount, value, sender, receiver, tx_type] =
    samples[index % samples.length];
  const from_exchange = exchanges.includes(sender) ? sender : null;
  const to_exchange = exchanges.includes(receiver) ? receiver : null;
  const flow =
    tx_type !== "transfer"
      ? tx_type
      : from_exchange && to_exchange
        ? from_exchange === to_exchange
          ? "internal"
          : "exchange_transfer"
        : to_exchange
          ? "inflow"
          : from_exchange
            ? "outflow"
            : "transfer";
  const timestamp = new Date(anchor - index * 22 * 60 * 1000).toISOString();
  const address = (side: string) =>
    `synthetic:${blockchain}:${side}:${index % samples.length}`;
  // Demonstrates the attention display; these scores are synthetic, not model output.
  const attention_score =
    flow === "internal" ? 35 : 45 + ((index * 7 + 17) % 46);
  return {
    id: `demo-event-${index + 1}`,
    source: "synthetic_demo",
    blockchain,
    tx_hash: `synthetic-${String(index + 1).padStart(12, "0")}`,
    timestamp,
    received_at: timestamp,
    symbol,
    tx_type,
    amount,
    value_usd: value,
    from_owner: sender,
    to_owner: receiver,
    from_exchange,
    to_exchange,
    flow,
    stablecoin_event: ["USDT", "USDC"].includes(symbol) ? tx_type : null,
    attention_score,
    score_details: {
      model: "synthetic-demo-v1",
      components: {
        synthetic_amount: attention_score - 25,
        synthetic_flow: 25,
      },
      history_samples: index,
      calibrated: false,
      percentile: null,
      meaning:
        "Synthetic UI example; not a risk probability or a calibrated score.",
    },
    explorer_url: null,
    addresses: [
      {
        address: address("sender"),
        side: "in",
        amount,
        balance: "500000",
        owner: sender,
      },
      {
        address: address("receiver"),
        side: "out",
        amount,
        balance: "750000",
        owner: receiver,
      },
    ],
  };
}
const transactions = Array.from({ length: 60 }, (_, index) =>
  buildTransaction(index),
);
let rules: Rule[] = [
  {
    id: "demo-btc",
    name: "BTC ≥ 100",
    enabled: true,
    notify: true,
    min_usd: null,
    min_amount: "100",
    symbols: ["BTC"],
    tx_types: [],
    flows: [],
    exchanges: [],
    min_score: 0,
    include_internal: false,
  },
  {
    id: "demo-usd",
    name: "Transfers ≥ $1M",
    enabled: true,
    notify: true,
    min_usd: "1000000",
    min_amount: null,
    symbols: [],
    tx_types: ["transfer"],
    flows: [],
    exchanges: [],
    min_score: 0,
    include_internal: false,
  },
];
let watches: WatchAddress[] = [
  {
    id: "demo-watch",
    blockchain: "ethereum",
    address: "synthetic:ethereum:sender:1",
    label: "Synthetic ETH holder",
    enabled: true,
    notify: true,
    dormant_days: 180,
  },
];
let labels: Label[] = [];
const notifications: Notification[] = ["sent", "pending", "dead"].map(
  (status, index) => ({
    id: `demo-notice-${index}`,
    transaction_id: transactions[index].id,
    status,
    attempts: status === "dead" ? 6 : 1,
    available_at: transactions[index].timestamp,
    last_error: status === "dead" ? "synthetic_delivery_failure" : null,
    message_id: status === "sent" ? "synthetic-message" : null,
    created_at: transactions[index].timestamp,
    sent_at: status === "sent" ? transactions[index].timestamp : null,
  }),
);
const sum = (items: Transaction[], field: "value_usd" | "amount") =>
  items.reduce((total, item) => total + Number(item[field]), 0).toFixed(0);
const inWindow = (hours: number) =>
  transactions.filter(
    (item) => Date.parse(item.timestamp) >= Date.now() - hours * 3600000,
  );

export async function demoRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const url = new URL(path, "https://synthetic.invalid");
  const route = url.pathname;
  const method = options.method || "GET";
  const body = typeof options.body === "string" ? JSON.parse(options.body) : {};
  const hours = Number(url.searchParams.get("hours") || 24);
  const observed = inWindow(hours);
  let result: unknown;
  if (route === "/system/status") {
    result = {
      collector: { status: "demo", heartbeat_stale: false },
      states: { notifier: { status: "demo" } },
      api_key_configured: false,
      telegram_enabled: false,
      telegram_configured: false,
      collection: {
        source: "synthetic_demo",
        symbols: ["BTC", "ETH", "USDT", "USDC", "XRP", "TRX"],
        min_value_usd: 1000000,
        hourly_alert_limit: 100,
        replay_window_seconds: 300,
        coverage: "Browser-only synthetic examples. No live collection.",
      },
      gaps: [],
      rejected_events: 0,
      score_model: "synthetic-demo-v1",
    } satisfies Status;
  } else if (route === "/analytics/overview") {
    result = {
      hours,
      transactions: observed.length,
      value_usd: sum(observed, "value_usd"),
      internal_transactions: observed.filter((item) => item.flow === "internal")
        .length,
      high_attention: observed.filter((item) => item.attention_score >= 60)
        .length,
      assets: [...new Set(observed.map((item) => item.symbol))].map(
        (symbol) => {
          const items = observed.filter((item) => item.symbol === symbol);
          return {
            symbol,
            count: items.length,
            value_usd: sum(items, "value_usd"),
          };
        },
      ),
      notifications: Object.fromEntries(
        ["sent", "pending", "dead"].map((state) => [
          state,
          notifications.filter((item) => item.status === state).length,
        ]),
      ),
    } satisfies Overview;
  } else if (route === "/transactions") {
    const items = transactions.filter(
      (item) =>
        (!url.searchParams.get("symbol") ||
          item.symbol === url.searchParams.get("symbol")) &&
        (!url.searchParams.get("flow") ||
          item.flow === url.searchParams.get("flow")) &&
        Number(item.value_usd) >= Number(url.searchParams.get("min_usd") || 0),
    );
    const size = Number(url.searchParams.get("page_size") || 30);
    const offset = (Number(url.searchParams.get("page") || 1) - 1) * size;
    result = { items: items.slice(offset, offset + size), total: items.length };
  } else if (route.startsWith("/transactions/")) {
    result = transactions.find((item) => item.id === route.split("/")[2]);
  } else if (route === "/analytics/flows") {
    const rows = exchanges.map((exchange) => {
      const incoming = observed.filter(
        (item) =>
          item.to_exchange === exchange &&
          ["inflow", "exchange_transfer"].includes(item.flow),
      );
      const outgoing = observed.filter(
        (item) =>
          item.from_exchange === exchange &&
          ["outflow", "exchange_transfer"].includes(item.flow),
      );
      return {
        exchange,
        inflow_usd: sum(incoming, "value_usd"),
        outflow_usd: sum(outgoing, "value_usd"),
        net_usd: String(
          Number(sum(incoming, "value_usd")) -
            Number(sum(outgoing, "value_usd")),
        ),
        count: incoming.length + outgoing.length,
      };
    });
    const series = new Map<
      string,
      {
        timestamp: string;
        exchange: string;
        inflow_usd: string;
        outflow_usd: string;
      }
    >();
    for (const item of observed.filter((item) =>
      ["inflow", "outflow", "exchange_transfer"].includes(item.flow),
    )) {
      const timestamp = item.timestamp.slice(0, 13) + ":00:00Z";
      for (const exchange of exchanges) {
        const key = timestamp + exchange;
        const bucket = series.get(key) || {
          timestamp,
          exchange,
          inflow_usd: "0",
          outflow_usd: "0",
        };
        if (item.to_exchange === exchange)
          bucket.inflow_usd = String(
            Number(bucket.inflow_usd) + Number(item.value_usd),
          );
        if (item.from_exchange === exchange)
          bucket.outflow_usd = String(
            Number(bucket.outflow_usd) + Number(item.value_usd),
          );
        series.set(key, bucket);
      }
    }
    const assets = exchanges.flatMap((exchange) =>
      [...new Set(observed.map((item) => item.symbol))].map((symbol) => ({
        exchange,
        symbol,
        inflow: sum(
          observed.filter(
            (item) =>
              item.symbol === symbol &&
              item.to_exchange === exchange &&
              item.flow !== "internal",
          ),
          "amount",
        ),
        outflow: sum(
          observed.filter(
            (item) =>
              item.symbol === symbol &&
              item.from_exchange === exchange &&
              item.flow !== "internal",
          ),
          "amount",
        ),
      })),
    );
    result = {
      hours,
      exchanges: rows,
      assets,
      series: [...series.values()].sort((a, b) =>
        a.timestamp.localeCompare(b.timestamp),
      ),
      method: "Synthetic examples; internal transfers excluded.",
    } satisfies Flows;
  } else if (route === "/analytics/stablecoins") {
    const grouped = new Map<string, Transaction[]>();
    for (const item of observed.filter((item) =>
      ["USDT", "USDC"].includes(item.symbol),
    )) {
      const key = [item.symbol, item.blockchain, item.tx_type].join(":");
      grouped.set(key, [...(grouped.get(key) || []), item]);
    }
    result = {
      hours,
      by_chain: [...grouped.values()].map((items) => ({
        symbol: items[0].symbol,
        blockchain: items[0].blockchain,
        type: items[0].tx_type,
        count: items.length,
        amount: sum(items, "amount"),
        value_usd: sum(items, "value_usd"),
      })),
      coverage: "Synthetic examples only; not circulating supply.",
    } satisfies Stablecoins;
  } else if (route === "/rules" || route.startsWith("/rules/")) {
    const id = route.split("/")[2];
    if (method === "POST") {
      const item: Rule = { ...body, id: crypto.randomUUID() };
      rules.push(item);
      result = item;
    } else if (method === "PUT") {
      rules = rules.map((item) => (item.id === id ? { ...body, id } : item));
      result = rules.find((item) => item.id === id);
    } else if (method === "DELETE") {
      rules = rules.filter((item) => item.id !== id);
      return undefined as T;
    } else result = rules;
  } else if (route === "/watchlist") {
    if (method === "POST") {
      const item: WatchAddress = { ...body, id: crypto.randomUUID() };
      watches.push(item);
      result = item;
    } else result = watches;
  } else if (route.startsWith("/watchlist/")) {
    const [, , id, action] = route.split("/");
    const watch = watches.find((item) => item.id === id);
    if (method === "DELETE") {
      watches = watches.filter((item) => item.id !== id);
      return undefined as T;
    }
    if (!watch) throw new Error("Unknown demo watch address");
    const related = transactions.filter(
      (item) =>
        item.blockchain === watch.blockchain &&
        item.addresses.some((address) => address.address === watch.address),
    );
    if (action === "history") {
      result = {
        watch,
        transactions: related,
        assets: [...new Set(related.map((item) => item.symbol))].map(
          (symbol) => {
            const items = related.filter((item) => item.symbol === symbol);
            const incoming = items.filter((item) =>
              item.addresses.some(
                (address) =>
                  address.address === watch.address && address.side === "out",
              ),
            );
            const outgoing = items.filter((item) =>
              item.addresses.some(
                (address) =>
                  address.address === watch.address && address.side === "in",
              ),
            );
            return {
              symbol,
              observed_in: sum(incoming, "amount"),
              observed_out: sum(outgoing, "amount"),
              observed_delta: String(
                Number(sum(incoming, "amount")) -
                  Number(sum(outgoing, "amount")),
              ),
              reported_balance: "500000",
              balance_at: related[0]?.timestamp || null,
            };
          },
        ),
        coverage: "Synthetic observed history; not a live balance.",
      } satisfies WatchHistory;
    } else if (action === "graph") {
      result = {
        nodes: [
          { id: watch.address, name: watch.label, category: 0, symbolSize: 45 },
          ...related.slice(0, 5).map((item) => ({
            id: item.id,
            name: `${item.symbol} sample`,
            category: 1,
            symbolSize: 28,
          })),
        ],
        links: related.slice(0, 5).map((item) => ({
          source: watch.address,
          target: item.id,
          value: item.amount,
          symbol: item.symbol,
        })),
        truncated: related.length > 5,
        method: "Synthetic sample relationships",
      } satisfies Graph;
    }
  } else if (route === "/labels" || route.startsWith("/labels/")) {
    if (method === "POST") {
      const item: Label = { ...body, id: crypto.randomUUID() };
      labels.push(item);
      result = item;
    } else if (method === "DELETE") {
      labels = labels.filter((item) => item.id !== route.split("/")[2]);
      return undefined as T;
    } else result = labels;
  } else if (route === "/notifications") {
    result = { items: notifications, total: notifications.length };
  } else if (route.startsWith("/notifications/") && method === "POST") {
    const item = notifications.find((item) => item.id === route.split("/")[2]);
    if (item) {
      item.status = "pending";
      item.attempts = 0;
      item.last_error = null;
    }
    result = item;
  }
  if (result === undefined)
    throw new Error(`Unsupported demo request: ${method} ${route}`);
  return structuredClone(result) as T;
}
