# Interactive sandbox

[Open the demo](https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/) · [中文说明](#中文说明)

The demo is the same Vue application built in an explicit sandbox mode. It runs entirely in your browser: no login, backend, Docker, paid API key or Telegram bot is needed. It contains **synthetic examples only**, not live or historical market data. Example attention scores illustrate the interface and are not computed financial-risk estimates.

## A two-minute tour

1. Open a BTC event to inspect ownership, inputs/outputs and the score explanation. Synthetic hashes have no block-explorer link.
2. Open **Exchange flows** and compare the observation windows. Same-exchange movements are excluded from the totals.
3. Open **Address watchlist → View history** to see the sample balance snapshot and relationship graph.
4. Choose **Try alert rules**, create a BTC quantity rule, and toggle it. Changes live only in this page's memory.
5. Open **Notifications** and retry the synthetic failed delivery. No message is sent.
6. Switch between English and Chinese. Language preference persists locally; **Reset demo** clears the sample edits by reloading.

## Run locally

Node.js 22.12+ is enough:

```bash
cd frontend
npm ci
npm run dev:demo
```

Open the URL printed by Vite. For a static build and preview:

```bash
npm run build:demo
npm run preview:demo
```

The result is `frontend/dist-demo`; production `npm run build` writes to `frontend/dist`. The demo adapter and sample dataset are absent from the normal production bundle. A query parameter cannot enable the demo inside a production build.

For hosting below a path, set `VITE_BASE_PATH=/crypto-whale-monitor/` when building and testing. The Pages workflow verifies the **built files** under that path, including screen navigation, temporary rule edits, reload reset, language persistence, filtering, CSV downloads, address graphs, delivery retry and mobile width. It rejects API and external network requests made by the demo UI.

## Contribute to the experience

Translations are in `frontend/src/locales/en.json`; Chinese source phrases are the lookup keys. `npm run check:locales` validates coverage and interpolation placeholders. `npm run build` runs this check automatically. Custom rule names, owner labels and provider diagnostic text remain user/source content.

## 中文说明

[在线体验](https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/)无需密钥、登录或部署。所有交易、余额、评分、投递记录都是明确标记的**合成示例**，不代表实时行情。规则和标签修改仅在当前页面内存中保存；刷新即重置，不会采集真实交易或发送 Telegram 消息。语言偏好保存在本机浏览器。

本地运行：进入 `frontend`，依次执行 `npm ci`、`npm run dev:demo`。生产构建仍默认从空数据库开始，演示模式由构建参数控制，不能通过网址参数启用。真实数据采集需要自己的供应商凭据与相应授权。
