# Alert recipes / 实用规则

The **Alert rules → Start with a useful rule** panel installs these presets with one click. You can disable, delete or recreate them using the normal rule form. The preset button is disabled while a rule with its canonical name already exists. [Try it in the sandbox](https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/).

| Preset | Conditions that must all match | Interpretation |
| --- | --- | --- |
| Exchange inflow ≥ $10M | `transfer`, observed USD value ≥ 10,000,000, flow `inflow` | A clearly attributed external transfer into an exchange. This does not establish that a sale occurred. |
| Stablecoin mint ≥ $50M | `mint`, symbol USDT or USDC, observed USD value ≥ 50,000,000 | A captured mint event. Treasury issuance does not establish the same quantity entered circulation. |
| BTC exchange outflow ≥ 100 | `transfer`, BTC amount ≥ 100, flow `outflow` | A clearly attributed exchange-to-external-wallet transfer. This does not establish a purchase. |

All presets exclude internal transfers and enable notification intent. Actual Telegram delivery also requires a configured bot and `TELEGRAM_ENABLED=true`. Notifications are created for **future ingested matching events**, not retroactively for stored history. Multiple matching rules still produce one outbox entry per event.

## Build your own

The form supports USD thresholds, a native quantity threshold for exactly one symbol, transaction type, observed flow, exchange filters and a minimum attention ranking. Conditions within a rule are ANDed; multiple rules are ORed.

- BTC ≥ 100: select BTC, set minimum native amount to `100`.
- ETH ≥ 1,000: select ETH, set minimum native amount to `1000`.
- USDT ≥ 5M: select USDT, set minimum native amount to `5000000`.
- Exchange inflow of USDT/USDC: select both symbols, set minimum USD value and flow `inflow`.
- Stablecoin burns: select USDT/USDC and transaction type `burn`.

**Coverage comes first.** Local rules cannot retrieve events excluded by the provider's upstream minimum USD value, asset subscription, hourly entitlement or plan coverage. A BTC quantity rule does not guarantee every 100 BTC transfer will arrive. Address-watch notifications have the same source limitations. Attention rankings are uncalibrated and should not be treated as probabilities.

## Review or integrate the presets

The authoritative definitions are in [`frontend/src/presets.ts`](../frontend/src/presets.ts). The dashboard submits the same validated `/api/rules` request as the custom form. Another client can send this bearer-authenticated JSON body:

```json
{
  "name": "Stablecoin mint >= $50M",
  "enabled": true,
  "notify": true,
  "min_usd": "50000000",
  "min_amount": null,
  "symbols": ["USDT", "USDC"],
  "tx_types": ["mint"],
  "flows": [],
  "exchanges": [],
  "min_score": 0,
  "include_internal": false
}
```

## 中文使用说明

进入“自定义告警规则”，可直接启用三种规则。模板只创建经过后端校验的普通规则，不绕过供应商覆盖限制；同名模板存在时按钮禁用。已有默认规则可以按需要关闭，避免低门槛规则仍触发更多通知。

规则内条件同时满足，多条规则间任意一条命中即可。规则只影响后续入库交易的通知，不会对历史交易补发。实际发送还需要自行配置 Telegram 并启用通知。交易所流入、流出、稳定币铸造与销毁均是观察到的事件，不能直接推断买卖行为、市场方向或流通供应变化。
