export interface Transaction {
  id: string;
  source: string;
  blockchain: string;
  tx_hash: string;
  timestamp: string;
  received_at: string;
  symbol: string;
  tx_type: string;
  amount: string;
  value_usd: string;
  from_owner: string;
  to_owner: string;
  from_exchange: string | null;
  to_exchange: string | null;
  flow: string;
  stablecoin_event: string | null;
  attention_score: number;
  score_details: {
    model: string;
    components: Record<string, number>;
    history_samples: number;
    calibrated: boolean;
    percentile: number | null;
    meaning: string;
  };
  explorer_url: string | null;
  addresses: {
    address: string;
    side: string;
    amount: string;
    balance: string | null;
    owner: string;
  }[];
}
export interface Rule {
  id: string;
  name: string;
  enabled: boolean;
  notify: boolean;
  min_usd: string | null;
  min_amount: string | null;
  symbols: string[];
  tx_types: string[];
  flows: string[];
  exchanges: string[];
  min_score: number;
  include_internal: boolean;
}
export interface WatchAddress {
  id: string;
  blockchain: string;
  address: string;
  label: string;
  enabled: boolean;
  notify: boolean;
  dormant_days: number;
}
export interface Notification {
  id: string;
  transaction_id: string;
  status: string;
  attempts: number;
  available_at: string;
  last_error: string | null;
  message_id: string | null;
  created_at: string;
  sent_at: string | null;
}
export interface Status {
  collector: { status: string; heartbeat_stale?: boolean; message?: string };
  states: Record<string, { status?: string; updated_at?: string }>;
  api_key_configured: boolean;
  telegram_enabled: boolean;
  telegram_configured: boolean;
  collection: {
    source: string;
    symbols: string[];
    min_value_usd: number;
    hourly_alert_limit: number;
    replay_window_seconds: number;
    coverage: string;
  };
  gaps: { id: string; start: string; end: string; reason: string }[];
  rejected_events: number;
  score_model: string;
}
export interface Overview {
  hours: number;
  transactions: number;
  value_usd: string;
  internal_transactions: number;
  high_attention: number;
  assets: { symbol: string; count: number; value_usd: string }[];
  notifications: Record<string, number>;
}
export interface Flows {
  hours: number;
  exchanges: {
    exchange: string;
    inflow_usd: string;
    outflow_usd: string;
    net_usd: string;
    count: number;
  }[];
  assets: {
    exchange: string;
    symbol: string;
    inflow: string;
    outflow: string;
  }[];
  series: {
    timestamp: string;
    exchange: string;
    inflow_usd: string;
    outflow_usd: string;
  }[];
  method: string;
}
export interface Stablecoins {
  hours: number;
  by_chain: {
    symbol: string;
    blockchain: string;
    type: string;
    count: number;
    amount: string;
    value_usd: string;
  }[];
  coverage: string;
}
export interface WatchHistory {
  watch: WatchAddress;
  assets: {
    symbol: string;
    observed_in: string;
    observed_out: string;
    observed_delta: string;
    reported_balance: string | null;
    balance_at: string | null;
  }[];
  transactions: Transaction[];
  coverage: string;
}
export interface Graph {
  nodes: { id: string; name: string; category: number; symbolSize: number }[];
  links: { source: string; target: string; value: string; symbol: string }[];
  truncated: boolean;
  method: string;
}
export interface Label {
  id: string;
  blockchain: string;
  address: string;
  owner: string;
  exchange: string | null;
}
