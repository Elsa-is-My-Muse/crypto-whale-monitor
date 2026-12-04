<script setup lang="ts">
import { locale, setLocale } from "../i18n";
</script>
<template>
  <button
    class="locale-switch"
    type="button"
    :aria-label="locale === 'zh-CN' ? 'Switch to English' : '切换为中文'"
    @click="setLocale(locale === 'zh-CN' ? 'en' : 'zh-CN')"
  >
    <span aria-hidden="true">◎</span> {{ locale === "zh-CN" ? "EN" : "中文" }}
  </button>
</template>
