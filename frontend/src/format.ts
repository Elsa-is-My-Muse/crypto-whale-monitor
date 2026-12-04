export function money(value: string | number, compact = false): string {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: compact ? 1 : 0,
    notation: compact ? "compact" : "standard",
  }).format(number);
}
export function quantity(value: string | number): string {
  return new Intl.NumberFormat("en-US", { maximumFractionDigits: 6 }).format(
    Number(value),
  );
}
export function localTime(value: string): string {
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(new Date(value));
}
export const flowNames: Record<string, string> = {
  inflow: "交易所流入",
  outflow: "交易所流出",
  internal: "内部调仓",
  exchange_transfer: "交易所间转移",
  transfer: "普通转账",
  mint: "铸造 / Mint",
  burn: "销毁 / Burn",
};
export const stateNames: Record<string, string> = {
  connected: "实时采集中",
  connecting: "正在连接",
  subscribing: "订阅确认中",
  reconnecting: "断线重连中",
  waiting_configuration: "等待配置",
  provider_error: "数据源错误",
  not_started: "采集器未启动",
  disabled: "已关闭",
  running: "运行中",
  pending: "等待发送",
  retry: "等待重试",
  sending: "发送中",
  sent: "已送达",
  dead: "发送失败",
};
