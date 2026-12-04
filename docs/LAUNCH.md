# Release copy

Use these descriptions in a relevant community. Confirm that the demo and linked release checks pass before posting. No external messages are posted automatically.

## English

**Crypto Whale Monitor — self-hosted on-chain evidence and durable alerts**

I built an open-source dashboard for large crypto transfers, observed exchange flows, stablecoin events and watched addresses. The backend stores deduplicated Whale Alert events in PostgreSQL and sends matching Telegram alerts through a persistent retryable outbox.

Try the browser-only sandbox without keys: https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/

Source and Docker setup: https://github.com/Elsa-is-My-Muse/crypto-whale-monitor

The UI works in English and Chinese. The sandbox uses explicitly synthetic examples and sends no messages. Live collection requires your own Whale Alert credentials and suitable data rights. Source coverage is subscription-limited; attention rankings are uncalibrated, not trading predictions.

Feedback on onboarding, delivery recovery and future provider adapters is welcome. Reproducible bug reports and small contributions are especially useful.

## 中文

**Crypto Whale Monitor：可自部署的链上资金观察与可靠通知工具**

这个开源项目用于查看巨鲸转账、已观察到的交易所资金流向、稳定币事件和重点地址历史。后端通过 Whale Alert 官方接口采集、校验和去重，以 PostgreSQL 保存证据，并使用持久化消息队列可靠投递 Telegram 提醒。

无需密钥的在线体验：https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/

开源代码和 Docker 部署：https://github.com/Elsa-is-My-Muse/crypto-whale-monitor

界面支持中英文。演示站只使用明确标记的合成样本，不发送通知。真实采集需要自己的 Whale Alert 凭据与相应数据授权；订阅告警不是完整链上账本，关注评分未经校准，不是交易预测。

欢迎反馈部署与使用中的具体问题，也欢迎贡献翻译、规则示例和有测试证据的数据源适配。
