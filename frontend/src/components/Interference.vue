<script setup lang="ts">
import { ref, onMounted, watch, computed } from 'vue'
import type { Simulation } from '../types'
const props = defineProps<{ data: Simulation; selected: number; marks: boolean; measuring: boolean }>()
const emit = defineEmits<{ select: [radius: number] }>()
const canvas = ref<HTMLCanvasElement>()
const ring = computed(() => props.selected / props.data.parameters.extent * 50)
function draw() {
  const ctx = canvas.value?.getContext('2d')
  if (!ctx) return
  const size = 1024, image = ctx.createImageData(size, size)
  const { rgb, radiusMax, parameters } = props.data
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const radius = Math.hypot(x + .5 - size / 2, y + .5 - size / 2) * 2 * parameters.extent / size
    const t = radius / radiusMax * (rgb.length - 1)
    const i = Math.floor(t), a = t - i, offset = (y * size + x) * 4
    for (let c = 0; c < 3; c++) image.data[offset + c] = rgb[i][c] * (1 - a) + rgb[Math.min(i + 1, rgb.length - 1)][c] * a
    image.data[offset + 3] = 255
  }
  ctx.putImageData(image, 0, 0)
}
function click(e: MouseEvent) {
  const rect = canvas.value!.getBoundingClientRect()
  const r = Math.hypot((e.clientX - rect.left) / rect.width - .5, (e.clientY - rect.top) / rect.height - .5) * 2 * props.data.parameters.extent
  emit('select', Math.min(r, props.data.parameters.extent * .999))
}
onMounted(draw)
watch(() => props.data, draw)
defineExpose({ png: () => canvas.value!.toDataURL('image/png') })
</script>
<template>
  <div class="optical-field" :class="{ measuring }">
    <canvas ref="canvas" width="1024" height="1024" @click="click" aria-label="牛顿环数值干涉图，点击选择径向位置" />
    <svg viewBox="0 0 100 100" class="field-overlay" aria-hidden="true">
      <g v-if="marks && data.parameters.mode === 'mono'" stroke="#b5d3c3" stroke-width=".12" fill="none" opacity=".5">
        <circle v-for="r in data.rings.filter(r => r.dark && r.order < 10)" :key="r.order" cx="50" cy="50" :r="r.dark! / data.parameters.extent * 50" stroke-dasharray=".7 1" />
      </g>
      <g v-if="selected > 0" stroke="#effff8" stroke-width=".18" fill="none">
        <circle cx="50" cy="50" :r="ring" stroke-dasharray="1 1" />
        <path :d="`M${50-ring},50 H${50+ring} M${50-ring},48 V52 M${50+ring},48 V52`" />
      </g>
      <path d="M49,50 H51 M50,49 V51" stroke="#c5e6d5" stroke-width=".14" />
    </svg>
    <span class="field-label">{{ data.parameters.mode === 'mono' ? 'MONOCHROMATIC' : 'SPECTRAL INTEGRATION' }}<br><b>{{ data.parameters.mode === 'mono' ? (data.parameters.wavelength * 1e9).toFixed(1) + ' nm' : '380–780 nm' }}</b></span>
    <span class="field-scale"><i />{{ (data.parameters.extent * 500).toFixed(2) }} mm</span>
    <span class="field-corner">1024 × 1024<br>反射式 · 正入射</span>
  </div>
</template>
