<script setup lang="ts">
import { ref, watch, computed, onBeforeUnmount } from 'vue'
import type { Simulation } from '../types'
const props = defineProps<{ data: Simulation; selected: number; marks: boolean; measuring: boolean }>()
const emit = defineEmits<{ select: [radius: number]; error: [message: string] }>()
const canvas = ref<HTMLCanvasElement>()
const painted = ref(false)
const ring = computed(() => props.selected / props.data.parameters.extent * 50)
let generation = 0
async function draw() {
  const version = ++generation
  painted.value = false
  const image = new Image()
  image.src = props.data.image
  try {
    await image.decode()
    if (version !== generation) return
    const ctx = canvas.value?.getContext('2d')
    if (!ctx) return
    ctx.save()
    ctx.imageSmoothingEnabled = false
    ctx.translate(512, 512)
    for (const [x, y] of [[1, 1], [-1, 1], [-1, -1], [1, -1]]) {
      ctx.save(); ctx.scale(x, y); ctx.drawImage(image, 0, 0); ctx.restore()
    }
    ctx.restore()
    painted.value = true
  } catch (e) {
    if (version === generation) emit('error', `干涉图像解码失败：${String(e)}`)
  }
}
function click(e: MouseEvent) {
  const rect = canvas.value!.getBoundingClientRect()
  const r = Math.hypot((e.clientX - rect.left) / rect.width - .5, (e.clientY - rect.top) / rect.height - .5) * 2 * props.data.parameters.extent
  emit('select', Math.min(r, props.data.parameters.extent * .999))
}
watch(() => props.data.image, draw, { immediate: true, flush: 'post' })
onBeforeUnmount(() => { generation++ })
defineExpose({ png: () => canvas.value!.toDataURL('image/png') })
</script>
<template>
  <div class="optical-field" :class="{ measuring }">
    <canvas ref="canvas" width="1024" height="1024" :data-ready="painted" @click="click" aria-label="牛顿环数值干涉图，点击选择径向位置" />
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
