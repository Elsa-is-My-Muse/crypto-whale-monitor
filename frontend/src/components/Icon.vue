<script setup lang="ts">
withDefaults(defineProps<{ name: string; size?: number }>(), { size: 20 });
const paths: Record<string, string> = {
  grid: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
  pulse: "M2 12h5l3-8 4 16 3-8h5",
  flow: "M4 6h15m-4-4 4 4-4 4M20 18H5m4-4-4 4 4 4",
  wallet: "M20 7V4H4a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2h16V7H4M16 12h6v5h-6z",
  coin: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M15 8h-5a2 2 0 0 0 0 4h4a2 2 0 0 1 0 4H9m3-10v12",
  sliders: "M4 4v16m8-16v16m8-16v16M1 9h6m2 7h6m2-10h6",
  bell: "M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M9 21h6",
  settings:
    "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M9 3l-1 3-3 1-2 3 2 2-1 4 3 2 3-1 2 3 3-1 1-3 3-1 2-3-2-2 1-4-3-2-3 1-2-3z",
  arrow: "M4 12h16m-6-6 6 6-6 6",
  refresh:
    "M20 7v5h-5M4 17v-5h5M5 8a8 8 0 0 1 14-3l1 7M4 12l1 7a8 8 0 0 0 14-3",
  external: "M14 3h7v7m0-7L10 14M10 3H3v18h18v-7",
  plus: "M12 5v14M5 12h14",
  close: "M6 6l12 12M6 18 18 6",
  shield: "M12 2 3 6v6c0 5 9 10 9 10s9-5 9-10V6zM8 12l3 3 5-6",
  chevron: "M9 5l7 7-7 7",
  search: "M10 3a7 7 0 1 0 0 14 7 7 0 0 0 0-14m5 12 6 6",
  check: "M4 12l5 5L20 6",
};
</script>
<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.6"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path :d="paths[name] || paths.pulse" />
  </svg>
</template>
