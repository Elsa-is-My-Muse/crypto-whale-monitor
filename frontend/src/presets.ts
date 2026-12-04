import type { Rule } from "./types";

export interface RulePreset {
  title: string;
  description: string;
  rule: Omit<Rule, "id">;
}
const base = {
  enabled: true,
  notify: true,
  min_usd: null,
  min_amount: null,
  symbols: [],
  tx_types: ["transfer"],
  flows: [],
  exchanges: [],
  min_score: 0,
  include_internal: false,
} satisfies Omit<Rule, "id" | "name">;
export const rulePresets: RulePreset[] = [
  {
    title: "交易所流入 ≥ $10M",
    description: "关注明确归属交易所的外部转入。",
    rule: {
      ...base,
      name: "Exchange inflow >= $10M",
      min_usd: "10000000",
      flows: ["inflow"],
    },
  },
  {
    title: "稳定币铸造 ≥ $50M",
    description: "关注 USDT / USDC 的大额 Mint 事件。",
    rule: {
      ...base,
      name: "Stablecoin mint >= $50M",
      min_usd: "50000000",
      symbols: ["USDT", "USDC"],
      tx_types: ["mint"],
    },
  },
  {
    title: "BTC 交易所流出 ≥ 100",
    description: "关注交易所向外部钱包的大额 BTC 转移。",
    rule: {
      ...base,
      name: "BTC exchange outflow >= 100",
      min_amount: "100",
      symbols: ["BTC"],
      flows: ["outflow"],
    },
  },
];
