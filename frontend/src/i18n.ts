import { ref } from "vue";
import english from "./locales/en.json";

export type Locale = "en" | "zh-CN";
const messages: Record<string, string> = english;
function initialLocale(): Locale {
  try {
    const saved = localStorage.getItem("cwm-locale");
    if (saved === "en" || saved === "zh-CN") return saved;
  } catch {
    /* Storage may be unavailable in private embeds. */
  }
  return navigator.language.toLowerCase().startsWith("zh") ? "zh-CN" : "en";
}
export const locale = ref<Locale>(initialLocale());
export function t(
  key: string,
  params: Record<string, string | number> = {},
): string {
  const message = locale.value === "en" ? messages[key] || key : key;
  return message.replace(/\{(\w+)\}/g, (match, name: string) =>
    String(params[name] ?? match),
  );
}
export function setLocale(value: Locale): void {
  locale.value = value;
  document.documentElement.lang = value;
  try {
    localStorage.setItem("cwm-locale", value);
  } catch {
    /* Language still works without storage. */
  }
}
setLocale(locale.value);
