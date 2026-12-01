<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart, ScatterChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, MarkLineComponent, LegendComponent } from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
echarts.use([LineChart, ScatterChart, GridComponent, TooltipComponent, MarkLineComponent, LegendComponent, CanvasRenderer])
const props = defineProps<{ x: number[]; y: number[]; label: string; unit: string; dark: boolean; color?: string; fit?: number[]; marker?: number; xLabel?: string }>()
const el = ref<HTMLDivElement>()
let chart: echarts.ECharts | undefined
let observer: ResizeObserver
function draw() {
  const fg = props.dark ? '#8796a1' : '#65717a'
  const grid = props.dark ? '#273038' : '#e0e6e8'
  chart?.setOption({ animation: false, backgroundColor: 'transparent',
    textStyle: { fontFamily: 'system-ui' },
    grid: { top: props.fit ? 35 : 17, left: 50, right: 16, bottom: 35 },
    legend: props.fit ? { top: 0, right: 10, textStyle: { color: fg, fontSize: 10 } } : undefined,
    tooltip: { trigger: 'axis', valueFormatter: (v: unknown) => Number(v).toFixed(5) },
    xAxis: { type: 'value', name: props.xLabel || 'r / mm', nameLocation: 'middle', nameGap: 23, axisLabel: { color: fg }, nameTextStyle: { color: fg }, splitLine: { show: false }, axisLine: { lineStyle: { color: grid } } },
    yAxis: { type: 'value', name: props.unit, nameTextStyle: { color: fg }, axisLabel: { color: fg, formatter: (v: number) => +v.toPrecision(3) }, splitLine: { lineStyle: { color: grid } } },
    series: [{ name: props.label, type: props.fit ? 'scatter' : 'line', showSymbol: false, symbolSize: 7,
      data: props.x.map((x, i) => [x, props.y[i]]), lineStyle: { width: 1.8 }, itemStyle: { color: props.color || (props.dark ? '#8dddb9' : '#267958') },
      areaStyle: props.fit ? undefined : { opacity: .045 },
      markLine: props.marker === undefined ? undefined : { symbol: 'none', label: { show: false }, lineStyle: { color: '#a1aab1', type: 'dashed' }, data: [{ xAxis: props.marker }] } },
      ...(props.fit ? [{ name: '线性拟合', type: 'line', showSymbol: false, data: props.x.map((x, i) => [x, props.fit![i]]), lineStyle: { color: '#e8be7c', width: 1.5 } }] : [])]
  }, true)
}
onMounted(() => { chart = echarts.init(el.value!); observer = new ResizeObserver(() => chart?.resize()); observer.observe(el.value!); draw() })
watch(() => [props.x, props.y, props.dark, props.fit, props.marker], draw)
onBeforeUnmount(() => { observer?.disconnect(); chart?.dispose() })
defineExpose({ png: () => chart?.getDataURL({ type: 'png', pixelRatio: 2, backgroundColor: props.dark ? '#151d23' : '#fff' }) })
</script>
<template><div ref="el" class="plot" role="img" :aria-label="label" /></template>
