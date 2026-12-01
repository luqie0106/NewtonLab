<script setup lang="ts">
import { computed, onMounted, reactive, ref, shallowRef, watch } from 'vue'
import { NConfigProvider, NSlider, NInputNumber, NSelect, NSwitch, darkTheme } from 'naive-ui'
import { Aperture, ArrowUpRight, ChevronRight, Download, FlaskConical, Focus, Moon, RotateCcw, Ruler, ScanLine, Sun, Check, ArrowRight, Activity } from 'lucide-vue-next'
import katex from 'katex'
import { connect } from './bridge'
import type { Bridge, Fit, Parameters, Point, Reading, Simulation, Validation } from './types'
import Apparatus from './components/Apparatus.vue'
import Interference from './components/Interference.vue'
import Plot from './components/Plot.vue'

const defaults = { wavelength: 589.3, curvature: 1, index: 1, gap: 0, extent: 3, visibility: 1, geometry: 'paraxial', mode: 'mono' }
const controls = reactive({ ...defaults })
const si = (value: number, scale: number) => Number((value * scale).toPrecision(12))
const params = computed<Parameters>(() => ({ ...controls, wavelength: si(controls.wavelength, 1e-9), gap: si(controls.gap, 1e-6), extent: si(controls.extent, 1e-3), geometry: controls.geometry as Parameters['geometry'], mode: controls.mode as Parameters['mode'] }))
const dark = ref(localStorage.getItem('theme') !== 'light')
const tab = ref('simulation'), data = shallowRef<Simulation>(), plotData = shallowRef<Simulation>(), busy = ref(false), ready = ref(false)
const dragging = ref(false)
const error = ref(''), notice = ref(''), selected = ref(.001), selectedPoint = ref<Point>()
const marks = ref(false), order = ref(1), noise = ref(0), rows = ref<Reading[]>([]), fitResult = ref<Fit>()
const target = ref('curvature'), checks = ref<Validation[]>([]), preset = ref('standard')
const image = ref<InstanceType<typeof Interference>>(), fitPlot = ref<InstanceType<typeof Plot>>()
let api: Bridge, revision = 0, timer: ReturnType<typeof setTimeout> | undefined, inFlight = false, requested = false, lastPlot = 0
const parametersList = [
  { key: 'wavelength', name: '入射光波长', symbol: 'λ', unit: 'nm', min: 380, max: 780, step: .1 },
  { key: 'curvature', name: '透镜曲率半径', symbol: 'R', unit: 'm', min: .2, max: 5, step: .01 },
  { key: 'index', name: '薄膜折射率', symbol: 'n', unit: '', min: 1, max: 1.45, step: .01 },
  { key: 'gap', name: '中心间隙', symbol: 't₀', unit: 'μm', min: 0, max: 2, step: .01 },
  { key: 'extent', name: '观察半宽', symbol: 'a', unit: 'mm', min: .5, max: 5, step: .1 },
  { key: 'visibility', name: '条纹可见度', symbol: 'V', unit: '', min: 0, max: 1, step: .01 },
] as const
const presets = [
  { label: '01  标准单色光牛顿环', value: 'standard' }, { label: '02  波长对照 · 绿光 532 nm', value: 'wavelength' },
  { label: '03  曲率对照 · R = 2 m', value: 'curvature' }, { label: '04  中心间隙 · λ/4', value: 'gap' },
  { label: '05  白光牛顿环', value: 'white' }, { label: '06  曲率半径虚拟测量', value: 'measure' },
]
const formula = computed(() => katex.renderToString(String.raw`I(r)=\frac{1-V\cos\!\left(\frac{4\pi n\,t(r)}{\lambda}\right)}{2}`, { throwOnError: false }))
const radiusFormula = katex.renderToString(String.raw`r_k^2=\frac{Rk\lambda}{n}-2Rt_0`, { throwOnError: false })
const fitFormula = katex.renderToString(String.raw`D_k^2=\frac{4R\lambda}{n}\,k-8Rt_0`, { throwOnError: false })
const themeOverrides = computed(() => ({ common: { primaryColor: dark.value ? '#81c9a7' : '#267958', primaryColorHover: dark.value ? '#a0e6c2' : '#328f6a', borderRadius: '5px', fontFamily: 'Inter, -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", sans-serif' } }))
const chartX = computed(() => plotData.value?.radius.filter(r => r <= plotData.value!.parameters.extent).map(r => r * 1e3) || [])
const chartLight = computed(() => plotData.value?.intensity.slice(0, chartX.value.length) || [])
const chartThickness = computed(() => plotData.value?.thickness.slice(0, chartX.value.length).map(v => v * 1e6) || [])
const fitX = computed(() => rows.value.map(r => r.order))
const fitY = computed(() => rows.value.map(r => r.diameterSquared * 1e6))
const fitLine = computed(() => fitResult.value ? fitX.value.map(k => (fitResult.value!.slope * k + fitResult.value!.intercept) * 1e6) : undefined)
const firstRing = computed(() => data.value?.rings.find(r => r.dark !== null && r.dark > 0))

watch(dark, value => { localStorage.setItem('theme', value ? 'dark' : 'light'); document.documentElement.dataset.theme = value ? 'dark' : 'light' }, { immediate: true })
watch(params, () => {
  revision++; busy.value = true
  if (rows.value.length) rows.value = []
  fitResult.value = undefined
  requested = true
  // Throttle, not trailing debounce: continuous input must not starve frame production.
  if (!inFlight && timer === undefined) timer = setTimeout(() => { timer = undefined; void simulate() }, 16)
})
function endDrag() {
  dragging.value = false
  clearTimeout(timer); timer = undefined
  void simulate()
}
watch(target, () => { fitResult.value = undefined })
async function attempt(action: () => Promise<void>) {
  error.value = ''; notice.value = ''
  try { await action() } catch (e) { error.value = e instanceof Error ? e.message : String(e) }
}
async function simulate() {
  if (!api) return
  requested = true
  if (inFlight) return
  inFlight = true
  try {
    while (requested) {
      requested = false
      const version = revision, p = { ...params.value }
      busy.value = true
      try {
        const result = await api.simulate(p)
        // Ordered intermediate frames remain useful while dragging. On release,
        // only the exact latest revision is accepted and all plots are refreshed.
        if (version !== revision && !dragging.value) continue
        data.value = result
        if (!dragging.value || performance.now() - lastPlot > 100) {
          plotData.value = result
          lastPlot = performance.now()
        }
        if (!dragging.value) await selectRadius(Math.min(selected.value, p.extent * .999))
        error.value = ''
      } catch (e) { if (version === revision) error.value = String(e) }
      finally { if (version === revision) busy.value = false }
    }
  } finally { inFlight = false }
}
async function selectRadius(radius: number) {
  selected.value = radius
  if (!api) return
  const version = revision
  const result = await api.inspect_point({ ...params.value }, radius)
  if (version === revision && selected.value === radius) selectedPoint.value = result
  const nearest = data.value?.rings.filter(r => r.dark && r.order > 0).sort((a, b) => Math.abs(a.dark! - radius) - Math.abs(b.dark! - radius))[0]
  if (nearest) order.value = nearest.order
}
function loadPreset(value: string) {
  Object.assign(controls, defaults)
  if (value === 'wavelength') controls.wavelength = 532
  if (value === 'curvature') controls.curvature = 2
  if (value === 'gap') controls.gap = defaults.wavelength / 4000
  if (value === 'white') { controls.mode = 'white'; controls.extent = 1.5 }
  tab.value = value === 'measure' ? 'measurement' : 'simulation'
}
async function record(auto = false) {
  await attempt(async () => {
    const version = revision
    const result = auto ? await api.auto_measure({ ...params.value }, noise.value) : [await api.measure({ ...params.value }, selected.value, order.value, noise.value)]
    if (version !== revision) return
    rows.value = [...(auto ? [] : rows.value.filter(r => r.order !== result[0].order)), ...result].sort((a, b) => a.order - b.order)
    fitResult.value = undefined
    if (!auto) await selectRadius(result[0].sampledRadius)
  })
}
async function runFit() {
  await attempt(async () => { const version = revision; const result = await api.fit({ ...params.value }, JSON.parse(JSON.stringify(rows.value)), target.value); if (version === revision) fitResult.value = result })
}
async function save(name: string, content: string) {
  await attempt(async () => { if (await api.export_file(name, content)) notice.value = `已保存 ${name}` })
}
function exportCsv() {
  const header = 'order,left_m,right_m,diameter_m,diameter_squared_m2,noise_um,wavelength_m,curvature_m,index,gap_m,geometry,source'
  const body = rows.value.map(r => [r.order, r.left, r.right, r.diameter, r.diameterSquared, r.noiseUm, r.parameters.wavelength, r.parameters.curvature, r.parameters.index, r.parameters.gap, r.parameters.geometry, r.source].join(','))
  void save('NewtonLab-measurements.csv', [header, ...body].join('\r\n'))
}
onMounted(() => attempt(async () => { api = await connect(); ready.value = true; await simulate(); checks.value = await api.validate() }))
</script>

<template>
  <n-config-provider :theme="dark ? darkTheme : null" :theme-overrides="themeOverrides">
    <div class="app-shell">
      <header class="topbar">
        <div class="brand"><div class="brand-icon"><Aperture :size="26" /></div><strong>Newton<span>Lab</span><small>光学虚拟实验室</small></strong><span class="version">v0.1.1</span></div>
        <nav aria-label="实验工作模式">
          <button :class="{ active: tab === 'simulation' }" @click="tab = 'simulation'"><Focus :size="16" />干涉仿真</button>
          <button :class="{ active: tab === 'measurement' }" @click="tab = 'measurement'"><Ruler :size="16" />虚拟测量</button>
          <button :class="{ active: tab === 'validation' }" @click="tab = 'validation'"><FlaskConical :size="16" />理论验证</button>
        </nav>
        <div class="top-actions"><button class="icon-button" aria-label="切换深浅主题" @click="dark = !dark"><Sun v-if="dark" :size="18" /><Moon v-else :size="18" /></button><button class="button subtle" :disabled="!data" @click="save('NewtonLab-experiment.json', JSON.stringify({ version: '0.1.1', units: 'SI', parameters: params, measurements: rows, fit: fitResult }, null, 2))"><Download :size="15" />导出实验</button></div>
      </header>

      <div class="workspace">
        <aside class="sidebar">
          <div class="sidebar-intro"><span class="eyebrow">EXPERIMENT 01 / WAVE OPTICS</span><h1>牛顿环干涉</h1><p>在光与暗之间，测量微小的世界。</p></div>
          <div class="section-title"><span>实验场景</span><span class="dim">PRESET</span></div>
          <n-select v-model:value="preset" :options="presets" @update:value="loadPreset" aria-label="实验预设" />
          <div class="section-title apparatus-title"><span>实验装置</span><span class="tag">反射式</span></div>
          <Apparatus :p="params" :point="selectedPoint" />
          <div class="section-title parameters-title"><span>光学参数</span><button class="text-button" @click="Object.assign(controls, defaults); preset = 'standard'"><RotateCcw :size="12" />重置</button></div>
          <div class="light-selector"><button :class="{ selected: controls.mode === 'mono' }" @click="controls.mode = 'mono'">单色光</button><button :class="{ selected: controls.mode === 'white' }" @click="controls.mode = 'white'">白光</button></div>
          <div v-for="p in parametersList" :key="p.key" class="parameter" :class="{ muted: p.key === 'wavelength' && controls.mode === 'white' }">
            <label :for="p.key"><span><i>{{ p.symbol }}</i>{{ p.name }}</span><span class="unit">{{ p.unit }}</span></label>
            <div class="parameter-input"><n-slider :value="controls[p.key]" :min="p.min" :max="p.max" :step="p.step" :disabled="p.key === 'wavelength' && controls.mode === 'white'" :aria-label="p.name" @dragstart="dragging = true" @dragend="endDrag" @update:value="v => controls[p.key] = v" /><n-input-number :id="p.key" :value="controls[p.key]" :min="p.min" :max="p.max" :step="p.step" :show-button="false" size="small" :disabled="p.key === 'wavelength' && controls.mode === 'white'" :aria-label="p.name" @update:value="v => { if(v !== null) controls[p.key] = v }" /></div>
            <div v-if="p.key === 'wavelength' && controls.mode === 'mono'" class="laser-presets"><button v-for="v in [405, 532, 589.3, 632.8]" :key="v" @click="controls.wavelength = v" :class="{ chosen: controls.wavelength === v }">{{ v }}</button></div>
          </div>
          <div class="geometry-control"><span>厚度模型</span><n-select v-model:value="controls.geometry" size="small" :options="[{ label: '近轴近似', value: 'paraxial' }, { label: '精确球面', value: 'spherical' }]" aria-label="厚度模型" /></div>
          <p class="sidebar-note">法向入射 · 双光束 · 玻璃折射率高于薄膜<br>所有计算统一使用 SI 单位</p>
        </aside>

        <main>
          <div class="page-heading"><div><div class="breadcrumb">光学实验 <ChevronRight :size="12" /> 牛顿环 <ChevronRight :size="12" /><span>{{ tab === 'simulation' ? '干涉仿真' : tab === 'measurement' ? '虚拟测量' : '理论验证' }}</span></div><h2>{{ tab === 'simulation' ? '让干涉现象，清晰可见。' : tab === 'measurement' ? '从条纹读数，回到物理规律。' : '用数值证据，验证经典理论。' }}</h2><p>{{ tab === 'simulation' ? '调节光学参数，探索等厚干涉的形成与变化。' : tab === 'measurement' ? '选择暗环、读取直径，通过线性拟合反演未知量。' : '以独立解析关系对照数值光强极小值。' }}</p></div><div class="engine-status"><i :class="{ loading: busy }" />{{ busy ? '正在计算' : ready ? '计算引擎已连接' : '等待 Python 桥接' }}<span>NumPy / SciPy</span></div></div>
          <div v-if="error" class="alert" role="alert">{{ error }}</div><div v-if="notice" class="notice" role="status">{{ notice }}</div>

          <template v-if="data && tab !== 'validation'">
            <div class="simulation-grid">
              <section class="panel image-panel"><div class="panel-heading"><div><span class="panel-number">01</span><h3>干涉视场</h3><span class="tag">{{ controls.mode === 'mono' ? '单色光' : '白光积分' }}</span></div><button class="icon-button" title="保存干涉图 PNG" aria-label="保存干涉图 PNG" @click="save('NewtonLab-interference.png', image!.png())"><Download :size="16" /></button></div>
                <Interference ref="image" :data="data" :selected="selected" :marks="marks" :measuring="tab === 'measurement'" @select="r => attempt(() => selectRadius(r))" @error="message => error = message" />
                <div class="field-toolbar"><span><ScanLine :size="14" />点击视场选择径向位置</span><label><n-switch v-model:value="marks" size="small" />理论暗环标记</label></div>
              </section>
              <div class="analysis-column">
                <section class="panel"><div class="panel-heading"><div><Activity :size="15" /><h3>径向光强</h3></div><span class="legend-dot">{{ controls.mode === 'mono' ? 'I norm' : 'Y / Ywhite' }}</span></div><Plot :x="chartX" :y="chartLight" label="径向光强" unit="归一化光强" :dark="dark" :marker="selected * 1e3" /></section>
                <section class="panel"><div class="panel-heading"><div><span class="curve-icon">⌒</span><h3>薄膜厚度</h3></div><span class="dim">{{ controls.geometry === 'paraxial' ? '近轴近似' : '球面几何' }}</span></div><Plot :x="chartX" :y="chartThickness" label="薄膜厚度" unit="t / μm" color="#b8a6dc" :dark="dark" :marker="selected * 1e3" /></section>
                <section class="panel point-panel"><div class="panel-heading"><div><Focus :size="15" /><h3>选定位置</h3></div><span class="mint">r = {{ (selected * 1e3).toFixed(3) }} mm</span></div><div v-if="selectedPoint" class="point-values"><div><span>薄膜厚度 t</span><b>{{ (selectedPoint.thickness * 1e6).toFixed(4) }} <small>μm</small></b></div><div><span>几何光程差 2nt</span><b>{{ (selectedPoint.opd * 1e6).toFixed(4) }} <small>μm</small></b></div><div><span>总相位差（含 π）</span><b>{{ (selectedPoint.phase / Math.PI).toFixed(3) }} <small>π rad</small></b></div></div><p v-if="controls.mode === 'white'" class="microcopy">相位按参考 λ = {{ controls.wavelength }} nm 显示；白光对各波长独立积分。</p></section>
              </div>
            </div>

            <div v-if="tab === 'simulation'" class="summary-strip"><div><span>中心归一化光强</span><b>{{ data.centerIntensity.toFixed(4) }}<small>{{ data.centerIntensity < .001 ? '中心暗斑' : '非接触 / 非零对比度' }}</small></b></div><div><span>{{ controls.mode === 'white' ? '参考 λ 首个暗环' : '首个可见暗环半径' }}</span><b>{{ firstRing ? (firstRing.dark! * 1e3).toFixed(4) : '—' }} <em>mm</em></b></div><div><span>标尺像素分辨率</span><b>{{ (data.pixelPitch * 1e6).toFixed(2) }} <em>μm / px</em></b></div><div><span>当前观察宽度</span><b>{{ (controls.extent * 2).toFixed(1) }} <em>mm</em></b></div></div>
            <div v-if="tab === 'simulation'" class="bottom-grid"><section class="principle"><span class="eyebrow">THE PHYSICS BEHIND THE PATTERN</span><h3>薄膜等厚干涉</h3><div v-html="formula" /><p>光在薄膜上下表面反射后叠加。下表面反射引入 π 相变，因此接触中心在等强双光束下形成暗斑。</p><div class="formula-caption"><span v-html="radiusFormula" /><span>暗环 · 近轴模型</span></div><p v-if="controls.mode === 'white'">白光：等能光源 E，380–780 nm / 5 nm 光谱采样，CIE 1931 近似色匹配与 sRGB 转换。</p><button class="text-link" @click="tab = 'validation'">查看理论验证 <ArrowUpRight :size="14" /></button></section><section class="radii-table"><div class="section-title"><span>理论环半径 <small>/ mm</small></span><span class="dim">{{ controls.mode === 'white' ? '参考 λ · 非白光环序' : '解析结果' }}</span></div><div class="table-scroll short"><table><thead><tr><th>级次 k</th><th>暗环</th><th>明环</th></tr></thead><tbody><tr v-for="r in data.rings" :key="r.order" @click="r.dark !== null && attempt(() => selectRadius(r.dark!))"><td>{{ String(r.order).padStart(2, '0') }}</td><td>{{ r.dark === null ? '—' : (r.dark * 1e3).toFixed(4) }}</td><td>{{ r.bright === null ? '—' : (r.bright * 1e3).toFixed(4) }}</td></tr></tbody></table></div></section></div>

            <section v-if="tab === 'measurement'" class="measurement-section">
              <div class="section-title"><span>虚拟读数与反演</span><span class="dim">参数变化将清空当前读数</span></div>
              <div class="measurement-controls"><label>暗环级次 k<n-input-number v-model:value="order" :min="1" :max="1000" size="small" /></label><label>单端读数 σ / μm<n-input-number v-model:value="noise" :min="0" :max="50" size="small" /></label><button class="button primary" :disabled="busy || controls.mode === 'white' || controls.visibility < .05" @click="record(false)"><Ruler :size="14" />记录选中暗环</button><button class="button" :disabled="busy || controls.mode === 'white' || controls.visibility < .05" @click="record(true)">扫描数值暗环</button><button class="icon-button" aria-label="清空读数" @click="rows = []; fitResult = undefined"><RotateCcw :size="16" /></button></div>
              <p class="microcopy">点击视场后吸附至最近的数值光强极小值；在中心两侧用 1024 px 虚拟标尺读数。级次可手动校正。白光不用于单色暗环线性反演。</p>
              <div class="measurement-grid"><div><div class="table-scroll"><table><thead><tr><th>k</th><th>左 / mm</th><th>右 / mm</th><th>D² / mm²</th><th></th></tr></thead><tbody><tr v-for="r in rows" :key="r.order"><td>{{ r.order }}</td><td>{{ (r.left * 1e3).toFixed(4) }}</td><td>{{ (r.right * 1e3).toFixed(4) }}</td><td>{{ (r.diameterSquared * 1e6).toFixed(5) }}</td><td><button class="text-button" aria-label="删除读数" @click="rows = rows.filter(v => v.order !== r.order); fitResult = undefined">×</button></td></tr><tr v-if="!rows.length"><td colspan="5" class="empty-state">选择暗环记录读数，或扫描整个视场</td></tr></tbody></table></div><button class="text-link" :disabled="!rows.length" @click="exportCsv">导出测量 CSV <Download :size="13" /></button></div>
                <div class="fit-area"><div class="fit-actions"><n-select v-model:value="target" size="small" :options="[{ label: '已知 λ → 反演 R', value: 'curvature' }, { label: '已知 R → 反演 λ', value: 'wavelength' }]" /><button class="button primary" :disabled="rows.length < 3 || busy || controls.geometry !== 'paraxial'" @click="runFit">线性拟合 <ArrowRight :size="14" /></button></div><div v-if="controls.geometry === 'spherical'" class="microcopy">线性反演需切换至近轴模型；精确球面读数仍可导出。</div><Plot ref="fitPlot" :x="fitX" :y="fitY" :fit="fitLine || []" label="直径平方与级次拟合" unit="D² / mm²" x-label="暗环级次 k" :dark="dark" /><div class="fit-formula" v-html="fitFormula" /><template v-if="fitResult"><div class="fit-results"><div><span>{{ target === 'curvature' ? '反演 R' : '反演 λ' }}</span><b>{{ (fitResult.value * (target === 'wavelength' ? 1e9 : 1)).toFixed(5) }} {{ target === 'curvature' ? 'm' : 'nm' }}</b></div><div><span>相对误差</span><b>{{ (fitResult.relativeError * 100).toFixed(4) }}%</b></div><div><span>R²</span><b>{{ fitResult.rSquared.toFixed(7) }}</b></div></div><p class="microcopy">标准误差 {{ fitResult.standardError.toExponential(3) }} {{ target === 'curvature' ? 'm' : 'm（波长）' }} · D² 残差 RMSE {{ (fitResult.rmse * 1e6).toFixed(5) }} mm²</p><div class="export-links"><button class="text-link" @click="save('NewtonLab-fit.png', fitPlot!.png()!)">保存拟合图 <Download :size="13" /></button><button class="text-link" @click="save('NewtonLab-fit.json', JSON.stringify({ parameters: params, fit: fitResult }, null, 2))">保存拟合结果 <Download :size="13" /></button></div></template></div>
              </div>
            </section>
          </template>

          <section v-if="tab === 'validation'" class="validation-page"><div class="validation-summary"><div class="validation-icon"><Check :size="30" /></div><div><h3>{{ checks.filter(c => c.passed).length }} / {{ checks.length }} 项物理验证通过</h3><p>固定基准案例 · 32,769 点采样 · SciPy 极小值检测与亚采样插值</p></div><button class="button" @click="attempt(async () => { checks = await api.validate() })"><RotateCcw :size="14" />重新验证</button></div><div v-for="(c, i) in checks" :key="c.name" class="validation-row"><span class="validation-index">0{{ i + 1 }}</span><div><h3>{{ c.name }}</h3><p>{{ c.detail }}</p></div><span class="pass" :class="{ failed: !c.passed }"><Check :size="14" />{{ c.passed ? 'PASS' : 'FAIL' }}</span></div><div class="validation-explanation"><h3>验证方法与适用条件</h3><p>数值路径：径向网格 → 球面 / 近轴厚度 → 相位 → 光强 → 极小值定位。解析路径：独立教材关系 rₖ² = kλR。两条路径比较得到误差，而非重复生成理论半径。</p><p>基准为单色光、空气薄膜、中心接触、近轴模型与等强双光束。非接触和 n ≠ 1 时使用广义关系；当前实验参数在切换工作模式后保留。玻璃折射率假设为 1.52，薄膜折射率限定为 1–1.45。忽略多次反射、色散、吸收、衍射和装置像差。</p><button class="text-link" @click="save('NewtonLab-validation.json', JSON.stringify(checks, null, 2))">导出验证结果 <Download :size="14" /></button></div></section>
          <div v-if="!data && !error" class="loading-state">正在连接 Python 计算引擎…</div>
          <footer><span><i />NEWTONLAB <span class="footer-divider">/</span> 牛顿环干涉现象的交互式数值仿真与虚拟测量</span><span>大学物理 · 探索始于观察</span></footer>
        </main>
      </div>
    </div>
  </n-config-provider>
</template>
