import { ref } from "vue";
import { isDemo } from "./mode";
import { t } from "./i18n";

export const accessToken = ref("");
export const streamState = ref("polling");

export async function api<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  if (isDemo) {
    const { demoRequest } = await import("./demo");
    return demoRequest<T>(path, options);
  }
  const response = await fetch("/api" + path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken.value}`,
      ...options.headers,
    },
  });
  if (!response.ok) {
    let detail = `${t("请求失败")} (${response.status})`;
    try {
      const body = await response.json();
      detail =
        typeof body.detail === "string"
          ? body.detail
          : JSON.stringify(body.detail);
    } catch {
      /* Keep status without reflecting server HTML. */
    }
    throw new Error(detail);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export async function subscribeEvents(
  signal: AbortSignal,
  onTransaction: () => void,
): Promise<void> {
  if (isDemo) {
    streamState.value = "demo";
    return;
  }
  streamState.value = "connecting";
  try {
    const response = await fetch("/api/events", {
      headers: { Authorization: `Bearer ${accessToken.value}` },
      signal,
    });
    if (!response.ok || !response.body) throw new Error("stream unavailable");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    while (!signal.aborted) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split("\n\n");
      buffer = frames.pop() || "";
      for (const frame of frames) {
        if (frame.includes("event: connected")) streamState.value = "connected";
        if (frame.includes("event: transaction")) onTransaction();
        if (frame.includes("event: degraded")) streamState.value = "polling";
      }
    }
  } catch {
    /* Polling recovers when Redis or the SSE connection is unavailable. */
  } finally {
    streamState.value = "polling";
  }
}
