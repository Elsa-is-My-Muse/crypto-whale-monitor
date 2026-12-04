import { use } from "echarts/core";
import { GraphChart } from "echarts/charts";

export function enableGraph(): void {
  use([GraphChart]);
}
