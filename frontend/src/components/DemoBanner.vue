<script setup lang="ts">
import { t } from "../i18n";
defineEmits<{ navigate: [page: string] }>();
function resetDemo() {
  window.location.reload();
}
</script>
<template>
  <section class="demo-banner" :aria-label="t('交互演示')">
    <div class="demo-banner-copy">
      <span class="demo-badge">SANDBOX</span
      ><strong>{{ t("亲手试一试，先不配密钥。") }}</strong
      ><span>{{
        t(
          "全部为合成样本；修改仅在当前页面内存生效，刷新重置，不采集链上数据、不发送通知。",
        )
      }}</span>
    </div>
    <div class="demo-actions">
      <button @click="$emit('navigate', 'transactions')">
        {{ t("探索交易") }}
      </button>
      <button @click="$emit('navigate', 'rules')">
        {{ t("试用告警规则") }}
      </button>
      <button @click="resetDemo">{{ t("重置演示") }}</button>
      <a
        class="demo-deploy"
        href="https://github.com/Elsa-is-My-Muse/crypto-whale-monitor#run-with-docker"
        target="_blank"
        rel="noreferrer"
        >{{ t("部署自己的实例 ↗") }}</a
      >
    </div>
  </section>
</template>
