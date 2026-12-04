import { computed } from "vue";
import { locale, t } from "./i18n";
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
export function observationPeriod(hours: number): string {
  if (hours < 24)
    return hours === 1 ? t("1 小时") : t("{v0} 小时", { v0: hours });
  const days = hours / 24;
  return days === 1 ? t("1 天") : t("{v0} 天", { v0: days });
}
export function localTime(value: string): string {
  return new Intl.DateTimeFormat(locale.value, {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hour12: false,
  }).format(new Date(value));
}
export const flowNames = computed<Record<string, string>>(() => ({
  inflow: t("交易所流入"),
  outflow: t("交易所流出"),
  internal: t("内部调仓"),
  exchange_transfer: t("交易所间转移"),
  transfer: t("普通转账"),
  mint: t("铸造 / Mint"),
  burn: t("销毁 / Burn"),
}));
export const stateNames = computed<Record<string, string>>(() => ({
  demo: t("合成样本演示"),
  connected: t("实时采集中"),
  connecting: t("正在连接"),
  subscribing: t("订阅确认中"),
  reconnecting: t("断线重连中"),
  waiting_configuration: t("等待配置"),
  provider_error: t("数据源错误"),
  not_started: t("采集器未启动"),
  disabled: t("已关闭"),
  running: t("运行中"),
  pending: t("等待发送"),
  retry: t("等待重试"),
  sending: t("发送中"),
  sent: t("已送达"),
  dead: t("发送失败"),
}));
