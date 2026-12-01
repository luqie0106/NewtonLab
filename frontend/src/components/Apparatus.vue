<script setup lang="ts">
import { computed } from 'vue'
import type { Parameters, Point } from '../types'
const props = defineProps<{ p: Parameters; point?: Point }>()
const sag = computed(() => 18 + 26 / Math.sqrt(props.p.curvature))
const bottom = computed(() => 146 - props.p.gap * 1e6 * 9)
const x = computed(() => 150 - Math.min(1, (props.point?.radius || 0) / props.p.extent) * 90)
const surface = computed(() => bottom.value - sag.value * ((x.value - 150) / 118) ** 2)
</script>
<template>
  <svg class="apparatus" viewBox="0 0 300 212" role="img" aria-label="平凸透镜与玻璃平板、薄膜及两束反射光示意">
    <defs>
      <linearGradient id="glass" x2="0" y2="1"><stop stop-color="#7faac2" stop-opacity=".25"/><stop offset="1" stop-color="#7faac2" stop-opacity=".07"/></linearGradient>
      <marker id="arrow" markerWidth="5" markerHeight="5" refX="4" refY="2.5" orient="auto"><path d="M0 0 L5 2.5 L0 5" fill="#d6b575"/></marker>
    </defs>
    <path :d="`M32,64 H268 V${bottom-sag} Q150,${bottom+sag} 32,${bottom-sag} Z`" fill="url(#glass)" stroke="#7698aa" stroke-width="1"/>
    <path :d="`M32,${bottom-sag} Q150,${bottom+sag} 268,${bottom-sag} V146 H32 Z`" fill="#8dddb9" fill-opacity=".07"/>
    <rect x="25" y="146" width="250" height="22" rx="2" fill="url(#glass)" stroke="#7698aa"/>
    <path :d="`M${x} 15 V${surface}`" stroke="#d6b575" stroke-width="1.5" marker-end="url(#arrow)"/>
    <path :d="`M${x} ${surface} L${x+20} 26 M${x+9} 145 L${x+44} 26`" stroke="#d6b575" stroke-width="1.3" marker-end="url(#arrow)"/>
    <path :d="`M${x} ${surface} L${x+9} 145`" stroke="#d6b575" stroke-dasharray="3 3"/>
    <circle :cx="x+9" cy="146" r="3" fill="#8dddb9"/>
    <path :d="`M${x+20} ${surface} H${x+48} M${x+20} 145 H${x+48} M${x+40} ${surface} V145`" stroke="#8dddb9" stroke-width=".8"/>
    <text x="44" y="24">入射光</text><text x="154" y="27">反射 ① / ②</text>
    <text x="179" y="83">平凸透镜</text><text x="213" y="139" class="mint">薄膜 n</text>
    <text x="170" y="162">平面玻璃</text><text x="35" y="190">● ② 下表面反射：π 相变</text>
    <text x="35" y="206" class="dim">薄膜厚度视觉放大 · 光路为示意，非真实比例</text>
  </svg>
</template>
