<p align="center"><img src="frontend/public/whale.svg" width="76" alt="Crypto Whale Monitor"></p>
<h1 align="center">Crypto Whale Monitor</h1>
<p align="center"><strong>每一笔资金，都有迹可循。</strong><br>可自部署的链上资金情报与可靠 Telegram 通知系统。</p>
<p align="center"><a href="https://github.com/Elsa-is-My-Muse/crypto-whale-monitor/actions/workflows/ci.yml"><img src="https://github.com/Elsa-is-My-Muse/crypto-whale-monitor/actions/workflows/ci.yml/badge.svg" alt="CI"></a> <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-73cfa9" alt="MIT"></a></p>
<p align="center"><a href="https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/"><strong>免密钥在线体验 →</strong></a> · <a href="docs/ALERT_RECIPES.md">实用告警规则</a> · <a href="CONTRIBUTING.md">参与贡献</a></p>
<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="docs/DEPLOYMENT.md">部署指南</a> · <a href="docs/DATA_AND_LIMITATIONS.md">数据与局限</a></p>

![监控总览；所有数据均为已明确标记的合成测试样本](docs/assets/dashboard.png)

**截图来自独立浏览器测试，页面上明确标记了合成数据。正常部署从空数据库开始，不伪造实时行情。**

## v0.2 具备的功能

| 模块 | 当前能力 |
| --- | --- |
| 巨鲸交易监控 | 默认关注 BTC、ETH、USDT、USDC、XRP、TRX；保存金额、估值、时间、输入输出地址、机构归属、交易哈希及区块浏览器链接。支持分页、金额过滤、流向过滤及 CSV 导出。 |
| 交易所资金流向 | 识别 Binance、Coinbase、OKX、Kraken、Bitfinex。区分流入、流出、所间转移与内部调仓；混合归属交易保留不确定性。 |
| 地址追踪 | 观察地址、已采集历史、观察净变化、带时间的供应商余额快照、相对采集历史的休眠判断，以及“地址 → 交易 → 地址”的关系图。 |
| 稳定币监控 | 按链记录 USDT、USDC 的 Mint / Burn / Transfer。可筛选交易所转入，不直接把不同链同额事件认作桥接。 |
| 关注评分 | 可解释、带版本与历史样本数的启发式排序。**模型未校准，评分不是风险发生概率，不做市场预测。** |
| Telegram 通知 | 事务消息队列、事件去重、租约认领、指数退避、429 重试等待、失败死信和手动重新投递。 |

校准异常模型、完整链上历史回填、直接 RPC 余额查询、跨链桥归因属于[后续路线](docs/ROADMAP.md)。本版先把采集、持久化、证据和通知链路做好。

## 先试用，再部署

**[打开在线演示，无需密钥、账号或 Docker](https://Elsa-is-My-Muse.github.io/crypto-whale-monitor/)。** 可以筛选交易、比较资金流向、查看地址历史、创建规则和重试示例通知。演示仅使用合成数据，修改保存在页面内存中，刷新即重置，不会发送真实消息。界面支持中文 / English 即时切换。[两分钟上手指南](docs/DEMO.md#中文说明)。

只安装 Node.js 22.12+ 也可以本地体验：

```bash
cd frontend
npm ci
npm run dev:demo
```

在“自定义告警规则”中，可一键启用交易所流入 ≥ $10M、稳定币铸造 ≥ $50M、BTC 交易所流出 ≥ 100 三种规则。这些模板也适用于真实部署，通过相同的后端校验，不会突破上游数据源的覆盖范围。详见[实用规则说明](docs/ALERT_RECIPES.md)。

## Docker 一键启动

安装 Docker Desktop / Engine 与 Compose v2，然后执行：

```bash
git clone https://github.com/Elsa-is-My-Muse/crypto-whale-monitor.git
cd crypto-whale-monitor
python scripts/init_env.py
# 编辑 .env，配置自己的 WHALE_ALERT_API_KEY
docker compose up -d --build
```

打开 **http://localhost:8080**，使用本地 `.env` 的 `ADMIN_API_TOKEN` 登录。配置脚本会生成高强度随机数据库密码和访问令牌，不把它们输出到终端。也可以复制 `.env.example` 并手动填写。

没有 API Key 时可以启动和查看配置状态，**不会采集或生成链上交易**。Telegram 默认关闭；如需推送后续命中规则的交易，设置：

```dotenv
TELEGRAM_ENABLED=true
TELEGRAM_BOT_TOKEN=你自己的机器人令牌
TELEGRAM_CHAT_ID=你自己的聊天ID
```

修改后执行：

```bash
docker compose up -d --force-recreate api worker
docker compose logs --tail=100 worker
```

默认只向本机暴露 8080，PostgreSQL、Redis 和 API 不向宿主机开放端口。公网访问请配置自己的 HTTPS 反向代理。完整配置、备份和故障排查见[部署文档](docs/DEPLOYMENT.md)。

## 数据可靠性与边界

- 直接使用官方 Whale Alert WebSocket，处理官方嵌套交易结构，不抓网页或社交媒体充当正式数据源。
- 按链、哈希、资产与事件类型去重；交易与通知记录在同一个数据库事务中提交。
- 数据库租约只允许一个活跃采集连接；通知可以独立认领、重试和恢复。
- 固定订阅 ID 恢复官方支持的最长约 5 分钟断线数据。超过窗口的缺口会在界面明确显示，不宣称完整回填。
- Redis 仅负责实时事件分发；Redis 异常时页面自动回退到 15 秒轮询。通知状态始终存储于 PostgreSQL。
- Telegram 确认接收后才记为送达；但“已接收后进程崩溃、尚未记录成功”仍可能在重试时重复发送，消息内附事件 ID。

**Developer 告警覆盖的是订阅捕获事件，不是完整区块链账本。观察地址的小额交易可能不在该套餐数据中。** 上游过滤掉的数据，不能依靠本地规则恢复；完整历史、任意地址追踪和实时余额需要额外数据源。

官方当前 Developer 套餐为个人用途，具体权益、速率和价格请以[官方开发者页面](https://developer.whale-alert.io/)为准。MIT 许可证开放的是本项目代码，不授予第三方数据的再分发权。详细说明见[数据、评分与局限](docs/DATA_AND_LIMITATIONS.md)。

## 开发和测试

技术栈为 Python / FastAPI / PostgreSQL / Redis，前端 Vue 3 / TypeScript / ECharts。生产部署使用 Docker Compose，本地开发支持 SQLite。代码、接口、规则和运行约束见[架构文档](docs/ARCHITECTURE.md)。

```bash
python -m venv .venv
# 激活虚拟环境：PowerShell 使用 .\.venv\Scripts\Activate.ps1
# Linux/macOS 使用 source .venv/bin/activate
python -m pip install -r backend/requirements.lock
python -m pip install --no-deps -e backend
python -m app.cli init-db
python -m pytest backend/tests -q
python -m ruff check backend scripts
cd frontend
npm ci
npm run build
npx playwright install chromium
npm run test:e2e
npm run build:demo
npm run test:demo
```

浏览器测试会启动真实 API 与 Vue 页面，使用临时数据库和明确标记的合成样本，不调用真实数据源或发送 Telegram。Windows 可通过 `CWM_PYTHON` 指定虚拟环境解释器；已有 Chrome 时可设置 `CWM_BROWSER_CHANNEL=chrome`。

浏览器测试还会检查构建后的演示站、GitHub Pages 子路径、中英文切换、数据隔离和移动端宽度。

GitHub 对标调研和改进依据见 [GITHUB_RESEARCH.md](docs/GITHUB_RESEARCH.md)。使用交流可进入 [Discussions](https://github.com/Elsa-is-My-Muse/crypto-whale-monitor/discussions)；新贡献者可从翻译、部署文档、规则示例和键盘访问改进开始。

开源协作见 [CONTRIBUTING.md](CONTRIBUTING.md)，安全问题见 [SECURITY.md](SECURITY.md)，版本变化见 [CHANGELOG.md](CHANGELOG.md)。

MIT 许可。项目独立于 Whale Alert、交易所、稳定币发行方和 Telegram；不执行交易、不保管资产或私钥。所有信号仅供观察研判，不构成投资建议。
