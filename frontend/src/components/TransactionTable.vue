<script setup lang="ts">
import { t } from "../i18n";
import type { Transaction } from "../types";
import { flowNames, localTime, money, quantity } from "../format";
import Icon from "./Icon.vue";
defineProps<{ items: Transaction[]; loading?: boolean }>();
defineEmits<{ select: [transaction: Transaction] }>();
</script>
<template>
  <div class="table-scroll">
    <table class="transaction-table">
      <thead>
        <tr>
          <th>{{ t("资产 / 交易时间") }}</th>
          <th>{{ t("交易金额") }}</th>
          <th>{{ t("资金路径") }}</th>
          <th>{{ t("事件类型") }}</th>
          <th>{{ t("关注评分") }}</th>
          <th>
            <span class="sr-only">{{ t("详情") }}</span>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="tx in items" :key="tx.id" @click="$emit('select', tx)">
          <td>
            <div class="asset-cell">
              <span class="asset-icon" :class="tx.symbol.toLowerCase()">{{
                tx.symbol.slice(0, 1)
              }}</span>
              <div>
                <strong>{{ tx.symbol }}</strong><small>{{
                  localTime(tx.timestamp)
                }}</small>
              </div>
            </div>
          </td>
          <td>
            <strong class="mono"
              >{{ quantity(tx.amount) }}
              <span class="muted">{{ tx.symbol }}</span></strong
            ><small>{{ money(tx.value_usd) }}</small>
          </td>
          <td>
            <div class="route">
              <span :class="{ 'exchange-name': tx.from_exchange }">{{
                tx.from_owner
              }}</span><Icon name="arrow" :size="14" /><span
                :class="{ 'exchange-name': tx.to_exchange }"
                >{{ tx.to_owner }}</span
              >
            </div>
            <small>{{ tx.blockchain }} · {{ tx.tx_hash.slice(0, 10) }}…</small>
          </td>
          <td>
            <span class="tag" :class="tx.flow">{{
              flowNames[tx.flow] || tx.tx_type
            }}</span>
          </td>
          <td>
            <div class="score-cell" :class="{ high: tx.attention_score >= 60 }">
              <span>{{ tx.attention_score }}<small>/100</small></span>
              <div class="score-track">
                <i :style="{ width: tx.attention_score + '%' }"></i>
              </div>
            </div>
          </td>
          <td>
            <button
              class="icon-button"
              :aria-label="t('查看 ') + tx.symbol + t(' 交易详情')"
              @click.stop="$emit('select', tx)"
            >
              <Icon name="chevron" :size="17" />
            </button>
          </td>
        </tr>
        <tr v-if="!items.length">
          <td colspan="6">
            <div class="empty-state compact">
              <Icon name="pulse" :size="32" /><strong>{{
                loading ? t("正在读取链上事件") : t("暂无符合条件的交易")
              }}</strong>
              <p>
                {{
                  t(
                    "连接数据源后，真实交易将在此显示。调整过滤条件可查看更多事件。",
                  )
                }}
              </p>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
