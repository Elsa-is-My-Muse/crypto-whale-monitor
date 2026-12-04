<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from "vue";
import * as echarts from "echarts/core";
import { LineChart, PieChart } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import type { EChartsCoreOption } from "echarts/core";

echarts.use([
  LineChart,
  PieChart,
  GridComponent,
  LegendComponent,
  TooltipComponent,
  CanvasRenderer,
]);
const props = defineProps<{ option: EChartsCoreOption; label: string }>();
const container = ref<HTMLDivElement>();
let chart: echarts.ECharts | undefined;
let observer: ResizeObserver | undefined;
let disposed = false;
let generation = 0;
async function renderChart(): Promise<void> {
  const version = ++generation;
  const series = props.option.series;
  const entries = Array.isArray(series) ? series : series ? [series] : [];
  if (entries.some((item) => item.type === "graph")) {
    const { enableGraph } = await import("./graph");
    enableGraph();
  }
  if (disposed || version !== generation || !container.value) return;
  if (!chart) {
    chart = echarts.init(container.value, undefined, { renderer: "canvas" });
    observer = new ResizeObserver(() => chart?.resize());
    observer.observe(container.value);
  }
  chart.setOption(props.option, true);
}
onMounted(() => void renderChart());
watch(
  () => props.option,
  () => void renderChart(),
  { deep: true },
);
onBeforeUnmount(() => {
  disposed = true;
  generation += 1;
  observer?.disconnect();
  chart?.dispose();
});
</script>
<template>
  <div ref="container" class="chart" role="img" :aria-label="label"></div>
</template>
