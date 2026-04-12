<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted, watch } from 'vue'
import axios from 'axios'



interface InfluxPoint {
  time: string; value: number; field: string
  measurement: string; host: string; vmid: string; object: string
}
interface NodeMetrics { cpu: InfluxPoint[]; memory: InfluxPoint[] }
interface VMMetrics { system: InfluxPoint[]; network: InfluxPoint[]; disk: InfluxPoint[] }
interface VMMeta { vmid: string; name: string; node: string }

const STORAGE_KEY = 'nexus_monitoring_filter'
const DEFAULT_VM_LIMIT = 50

// ── Persistence ──────────────────────────────
function loadFilter() {
  try { return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null') } catch { return null }
}
function saveFilter(host: string, vmid: string, range: number) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify({ host, vmid, range })) } catch {}
}
function clearFilter() { localStorage.removeItem(STORAGE_KEY) }

// ── API ──────────────────────────────────────
const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
  headers: { 'Content-Type': 'application/json' },
})
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})
api.interceptors.response.use(r => r, err => {
  if (err.response?.status === 401) clearFilter()
  return Promise.reject(err)
})

// ── State ────────────────────────────────────
const saved = loadFilter()
const isLoading = ref(false)
const errorMsg = ref<string | null>(null)
const lastUpdated = ref<Date | null>(null)

const hosts = ref<string[]>([])
const vmMeta = ref<VMMeta[]>([])
const selectedHost = ref<string>(saved?.host ?? '')
const selectedVmid = ref<string>(saved?.vmid ?? '')
const rangeMinutes = ref<number>(saved?.range ?? 5)
const activeTab = ref<'nodes' | 'vms' | 'network' | 'disk'>('nodes')

const nodeMetrics = ref<NodeMetrics>({ cpu: [], memory: [] })
const vmMetrics = ref<VMMetrics>({ system: [], network: [], disk: [] })
const balloonData = ref<InfluxPoint[]>([])

let pollInterval: ReturnType<typeof setInterval> | null = null
const autoRefresh = ref(true)
const refreshSeconds = ref(15)

const isHostOpen = ref(false)
const isVmidOpen = ref(false)
const isTimeOpen = ref(false)
const vmSearchInside = ref('')
const searchQuery = ref('')
const sortKey = ref('vmid')
const sortOrder = ref<'asc' | 'desc'>('asc')

function closeAllDropdowns() {
  isHostOpen.value = false; isVmidOpen.value = false; isTimeOpen.value = false
}

// ── Computed ─────────────────────────────────
const nodes = computed(() =>
  Array.from(new Set(vmMeta.value.map(v => v.node).filter(Boolean))).sort()
)

const filteredVmsInside = computed(() => {
  let list = vmMeta.value
  if (selectedHost.value) list = list.filter(v => v.node === selectedHost.value)
  if (vmSearchInside.value.trim()) {
    const q = vmSearchInside.value.toLowerCase()
    list = list.filter(v => v.name.toLowerCase().includes(q) || String(v.vmid).includes(q))
  }
  return list.slice(0, DEFAULT_VM_LIMIT)
})

const selectedVmLabel = computed(() => {
  if (!selectedVmid.value) return 'Semua VM'
  const f = vmMeta.value.find(v => String(v.vmid) === String(selectedVmid.value))
  return f ? `${f.name} (${f.vmid})` : `VM ${selectedVmid.value}`
})

const rangeLabel = computed(() => rangeMinutes.value < 60 ? `${rangeMinutes.value} Menit` : `${rangeMinutes.value / 60} Jam`)

// ── Chart helpers ─────────────────────────────
function groupByHostAndField(data: InfluxPoint[]) {
  const r: Record<string, Record<string, { times: string[]; values: number[] }>> = {}
  for (const p of data) {
    const k = p.host || p.vmid || 'unknown'
    if (!r[k]) r[k] = {}
    r[k][p.field] ??= { times: [], values: [] }
    const entry = r[k][p.field]
    entry!.times.push(p.time)
    entry!.values.push(p.value)
  }
  return r
}

function groupByField(data: InfluxPoint[]) {
  const r: Record<string, { times: string[]; values: number[] }> = {}
  for (const p of data) {
    r[p.field] ??= { times: [], values: [] }
    const entry = r[p.field]
    entry!.times.push(p.time); entry!.values.push(p.value)
  }
  return r
}

function latestValue(data: InfluxPoint[], field: string) {
  const pts = data.filter(p => p.field === field)
  return pts.length ? pts[pts.length - 1]!.value : 0
}

function formatBytes(b: number) {
  if (!b || b === 0) return '0 B'
  const k = 1024, s = ['B','KB','MB','GB','TB']
  const i = Math.floor(Math.log(Math.abs(b)) / Math.log(k))
  return `${(b / Math.pow(k, i)).toFixed(1)} ${s[i]}`
}

function formatTime(iso: string) {
  return new Date(iso).toLocaleTimeString('id-ID', { hour: '2-digit', minute: '2-digit', second: '2-digit' })
}

function pct(used: number, total: number) {
  return !total ? 0 : Math.min(100, (used / total) * 100)
}

function buildSparkline(values: number[], width = 200, height = 40) {
  if (values.length < 2) return ''
  const min = Math.min(...values), max = Math.max(...values)
  const range = max - min || 1, step = width / (values.length - 1)
  const pts = values.map((v, i) => `${(i * step).toFixed(1)},${(height - ((v - min) / range) * height).toFixed(1)}`)
  return `M ${pts.join(' L ')}`
}

// ── Computed summaries ────────────────────────
const nodeCpuSummary = computed(() =>
  Object.entries(groupByHostAndField(nodeMetrics.value.cpu)).map(([host, fields]) => {
    const cpu = fields['cpu'] ?? { values: [], times: [] }
    const avg1 = fields['avg1'] ?? { values: [] }
    const latest = cpu.values[cpu.values.length - 1] ?? 0
    return { host, cpuPct: latest * 100, avg1: avg1.values[avg1.values.length - 1] ?? 0, sparkline: cpu.values.map(v => v * 100), times: cpu.times }
  })
)

const nodeMemSummary = computed(() =>
  Object.entries(groupByHostAndField(nodeMetrics.value.memory)).map(([host, fields]) => {
    const used = fields['memused']?.values.slice(-1)[0] ?? 0
    const total = fields['memtotal']?.values.slice(-1)[0] ?? 1
    const swapUsed = fields['swapused']?.values.slice(-1)[0] ?? 0
    const swapTotal = fields['swaptotal']?.values.slice(-1)[0] ?? 1
    const spark = (fields['memused']?.values ?? []).map((v, i) => pct(v, fields['memtotal']?.values[i] ?? 1))
    return { host, used, total, swapUsed, swapTotal, memPct: pct(used, total), swapPct: pct(swapUsed, swapTotal), sparkline: spark }
  })
)

const vmSystemSummary = computed(() => {
  const typeMap = new Map<string, string>()
  vmMetrics.value.system.forEach(p => { if (p.vmid && p.object) typeMap.set(String(p.vmid), p.object) })
  return Object.entries(groupByHostAndField(vmMetrics.value.system)).map(([vmid, fields]) => {
    const maxmem = fields['maxmem']?.values.slice(-1)[0] ?? 1
    const maxdisk = fields['maxdisk']?.values.slice(-1)[0] ?? 1
    return {
      vmid, object: typeMap.get(String(vmid)) ?? '',
      cpuPct: (fields['cpu']?.values.slice(-1)[0] ?? 0) * 100,
      mem: fields['mem']?.values.slice(-1)[0] ?? 0, maxmem,
      disk: fields['disk']?.values.slice(-1)[0] ?? 0, maxdisk,
      netin: fields['netin']?.values.slice(-1)[0] ?? 0,
      netout: fields['netout']?.values.slice(-1)[0] ?? 0,
      uptime: fields['uptime']?.values.slice(-1)[0] ?? 0,
      cpuSpark: (fields['cpu']?.values ?? []).map(v => v * 100),
      memSpark: (fields['mem']?.values ?? []).map((v, i) => pct(v, fields['maxmem']?.values[i] ?? maxmem)),
    }
  })
})

const netSummary = computed(() => groupByField(vmMetrics.value.network))
const diskSummary = computed(() => groupByField(vmMetrics.value.disk))

function toggleSort(key: string) {
  if (sortKey.value === key) sortOrder.value = sortOrder.value === 'asc' ? 'desc' : 'asc'
  else { sortKey.value = key; sortOrder.value = 'asc' }
}

const filteredAndSortedVMs = computed(() => {
  let r = [...vmSystemSummary.value]
  if (searchQuery.value) {
    const q = searchQuery.value.toLowerCase()
    r = r.filter(vm => vm.vmid.toLowerCase().includes(q))
  }
  r.sort((a, b) => {
    let va: any = (a as any)[sortKey.value], vb: any = (b as any)[sortKey.value]
    const na = parseFloat(va), nb = parseFloat(vb)
    if (!isNaN(na) && !isNaN(nb)) { va = na; vb = nb }
    if (va < vb) return sortOrder.value === 'asc' ? -1 : 1
    if (va > vb) return sortOrder.value === 'asc' ? 1 : -1
    return 0
  })
  return r.slice(0, DEFAULT_VM_LIMIT)
})

// ── Filter actions (save to localStorage) ────
function selectHost(h: string) {
  selectedHost.value = h; selectedVmid.value = ''
  isHostOpen.value = false; vmSearchInside.value = ''
  saveFilter(h, '', rangeMinutes.value)
}
function selectVmid(v: string) {
  selectedVmid.value = v; isVmidOpen.value = false; vmSearchInside.value = ''
  saveFilter(selectedHost.value, v, rangeMinutes.value)
}
function selectRange(r: number) {
  rangeMinutes.value = r; isTimeOpen.value = false
  saveFilter(selectedHost.value, selectedVmid.value, r)
}

// ── API calls ─────────────────────────────────
async function fetchMetadata() {
  try {
    const { data } = await api.get('/api/v1/monitoring/metadata')
    hosts.value = data.nodes ?? []
    vmMeta.value = (data.vms ?? []).map((v: any) => ({ ...v, vmid: String(v.vmid) }))
  } catch {}
}

async function fetchHosts() {
  try {
    const { data } = await api.get('/api/v1/monitoring/influx/hosts')
    hosts.value = Array.from(new Set([...hosts.value, ...(data.hosts ?? [])])).sort()
  } catch {}
}

async function fetchVmids() {
  try {
    const { data } = await api.get('/api/v1/monitoring/influx/vmids',
      { params: selectedHost.value ? { host: selectedHost.value } : {} })
    // Merge vmids dari InfluxDB ke vmMeta jika belum ada
    const influxIds: string[] = data.vmids ?? []
    influxIds.forEach(id => {
      if (!vmMeta.value.find(v => String(v.vmid) === String(id))) {
        vmMeta.value.push({ vmid: String(id), name: `VM ${id}`, node: selectedHost.value })
      }
    })
  } catch {}
}

async function fetchNodeMetrics() {
  try {
    const { data } = await api.post<NodeMetrics>('/api/v1/monitoring/influx/nodes', {
      range_minutes: rangeMinutes.value, host: selectedHost.value || null,
    })
    nodeMetrics.value = data
  } catch (e: any) { errorMsg.value = e?.response?.data?.error ?? 'Gagal memuat node metrics.' }
}

async function fetchVmMetrics() {
  try {
    const { data } = await api.post<VMMetrics>('/api/v1/monitoring/influx/vms', {
      range_minutes: rangeMinutes.value,
      host: selectedHost.value || null,
      vmid: selectedVmid.value || null,
    })
    vmMetrics.value = data
  } catch (e: any) { errorMsg.value = e?.response?.data?.error ?? 'Gagal memuat VM metrics.' }
}

async function fetchBalloon() {
  if (!selectedVmid.value) return
  try {
    const { data } = await api.post<InfluxPoint[]>('/api/v1/monitoring/influx/balloon', {
      range_minutes: rangeMinutes.value, vmid: selectedVmid.value,
    })
    balloonData.value = data
  } catch {}
}

async function refreshAll() {
  if (isLoading.value) return
  isLoading.value = true; errorMsg.value = null
  try {
    await Promise.all([fetchNodeMetrics(), fetchVmMetrics(), fetchBalloon()])
    lastUpdated.value = new Date()
  } catch { errorMsg.value = 'Gagal mengambil data dari InfluxDB.' }
  finally { isLoading.value = false }
}

function startPolling() {
  if (pollInterval) clearInterval(pollInterval)
  if (autoRefresh.value) pollInterval = setInterval(refreshAll, refreshSeconds.value * 1000)
}

// pagination
const currentPage = ref(1)
const itemsPerPage = ref(10) // Kamu bisa ubah jadi 5, 10, atau 25

// Penting: Reset ke halaman 1 jika user mengetik di search bar atau ganti filter
watch([searchQuery, selectedHost, selectedVmid], () => {
  currentPage.value = 1
})

// Hitung total halaman
const totalPages = computed(() => {
  return Math.ceil(filteredAndSortedVMs.value.length / itemsPerPage.value)
})

// Data yang sudah dipotong (sliced) untuk tampilan per halaman
const paginatedVMs = computed(() => {
  const start = (currentPage.value - 1) * itemsPerPage.value
  const end = start + itemsPerPage.value
  return filteredAndSortedVMs.value.slice(start, end)
})

watch(selectedHost, async () => { await fetchVmids(); await refreshAll() })
watch([selectedVmid, rangeMinutes], async () => { await refreshAll() })
watch([autoRefresh, refreshSeconds], startPolling)

onMounted(async () => {
  isLoading.value = true
  try {
    await fetchMetadata(); await fetchHosts(); await fetchVmids(); await refreshAll(); startPolling()
  } finally { isLoading.value = false }
})
onUnmounted(() => { if (pollInterval) clearInterval(pollInterval) })
</script>

<template>
  <div class="p-6 space-y-6">
    <!-- Backdrop untuk tutup dropdown -->
    <div v-if="isHostOpen || isVmidOpen || isTimeOpen" @click="closeAllDropdowns" class="fixed inset-0 z-50" />

    <!-- Header -->
    <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
      <div>
        <div class="flex items-center gap-3 mb-1">
          <div class="w-9 h-9 rounded-xl bg-emerald-100 dark:bg-emerald-900/30 flex items-center justify-center">
            <span class="select-none material-symbols-outlined text-emerald-600 dark:text-emerald-400 text-lg">monitoring</span>
          </div>
          <h2 class="text-2xl font-black tracking-tight text-slate-900 dark:text-white">Live Monitoring</h2>
          <div v-if="isLoading" class="w-4 h-4 border-2 border-emerald-500/30 border-t-emerald-500 rounded-full animate-spin"></div>
        </div>
        <p class="text-slate-500 dark:text-slate-400 text-sm ml-12">
          Real-time metrics dari Proxmox via InfluxDB
          <span v-if="lastUpdated" class="ml-2 text-[10px] font-mono text-slate-400">· diperbarui {{ lastUpdated.toLocaleTimeString('id-ID') }}</span>
        </p>
      </div>

      <!-- Controls -->
      <div class="flex flex-wrap items-center gap-2 ml-12 sm:ml-0">

        <!-- Dropdown: Node -->
        <div class="relative z-[60]">
          <button @click.stop="isHostOpen = !isHostOpen; isVmidOpen = false; isTimeOpen = false" type="button"
            class="flex items-center gap-2 px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-sm font-bold text-slate-700 dark:text-slate-300 hover:border-primary/50 transition-all shadow-sm">
            <span class="select-none material-symbols-outlined text-sm text-primary">dns</span>
            {{ selectedHost || 'Semua Node' }}
            <span class="select-none material-symbols-outlined text-xs transition-transform" :class="{ 'rotate-180': isHostOpen }">expand_more</span>
          </button>
          <Transition name="dropdown">
            <div v-if="isHostOpen" class="absolute z-[70] mt-2 w-52 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-xl py-1.5">
              <button @click="selectHost('')"
                class="w-full text-left px-4 py-2.5 text-xs font-bold transition-colors hover:bg-slate-50 dark:hover:bg-slate-800"
                :class="selectedHost === '' ? 'text-primary bg-primary/5' : 'text-slate-600 dark:text-slate-400'">
                🌐 Semua Node
              </button>
              <div v-if="hosts.length" class="border-t border-slate-100 dark:border-slate-800 mt-1 pt-1">
                <button v-for="h in hosts" :key="h" @click="selectHost(h)"
                  class="w-full text-left px-4 py-2.5 text-xs font-bold transition-colors hover:bg-slate-50 dark:hover:bg-slate-800"
                  :class="selectedHost === h ? 'text-primary bg-primary/5' : 'text-slate-600 dark:text-slate-400'">
                  🖥️ {{ h }}
                </button>
              </div>
              <p v-else class="px-4 py-2 text-[10px] text-slate-400">Tidak ada node terdeteksi.</p>
            </div>
          </Transition>
        </div>

        <!-- Dropdown: VM -->
        <div class="relative z-[60]">
          <button @click.stop="isVmidOpen = !isVmidOpen; isHostOpen = false; isTimeOpen = false" type="button"
            class="flex items-center gap-2 px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-sm font-bold text-slate-700 dark:text-slate-300 hover:border-primary/50 transition-all shadow-sm max-w-[200px]">
            <span class="select-none material-symbols-outlined text-sm text-primary">deployed_code</span>
            <span class="truncate">{{ selectedVmLabel }}</span>
            <span class="select-none material-symbols-outlined text-xs flex-shrink-0 transition-transform" :class="{ 'rotate-180': isVmidOpen }">expand_more</span>
          </button>
          <Transition name="dropdown">
            <div v-if="isVmidOpen" class="absolute z-[70] mt-2 w-72 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl shadow-2xl p-2">
              <div class="relative mb-2">
                <span class="absolute left-3 top-1/2 -translate-y-1/2 material-symbols-outlined text-slate-400 text-sm">search</span>
                <input v-model="vmSearchInside" type="text" placeholder="Cari nama atau VMID..."
                  class="w-full pl-9 pr-3 py-2 bg-slate-50 dark:bg-slate-800 rounded-lg text-xs focus:outline-none focus:ring-1 focus:ring-primary text-slate-900 dark:text-white" />
              </div>
              <div class="max-h-64 overflow-y-auto">
                <button @click="selectVmid('')"
                  class="w-full text-left px-3 py-2 text-xs font-bold rounded-lg transition-colors hover:bg-slate-50 dark:hover:bg-slate-800"
                  :class="selectedVmid === '' ? 'text-primary bg-primary/5' : 'text-slate-600 dark:text-slate-400'">
                  ⚙️ Semua VM/LXC <span class="text-[10px] text-slate-400 font-normal">(maks. {{ DEFAULT_VM_LIMIT }})</span>
                </button>
                <template v-for="node in nodes" :key="node">
                  <div v-if="filteredVmsInside.some(v => v.node === node)">
                    <div class="px-3 py-1.5 text-[10px] font-black text-slate-400 uppercase tracking-widest mt-1">🖥️ {{ node }}</div>
                    <button v-for="vm in filteredVmsInside.filter(v => v.node === node)" :key="vm.vmid"
                      @click="selectVmid(String(vm.vmid))"
                      class="w-full text-left px-3 py-2 text-xs rounded-lg flex justify-between items-center transition-colors hover:bg-primary/10 hover:text-primary"
                      :class="String(selectedVmid) === String(vm.vmid) ? 'text-primary bg-primary/5 font-black' : 'text-slate-600 dark:text-slate-400 font-bold'">
                      <span class="truncate">{{ vm.name }}</span>
                      <span class="font-mono text-[10px] opacity-50 flex-shrink-0 ml-2">{{ vm.vmid }}</span>
                    </button>
                  </div>
                </template>
                <!-- VM dari InfluxDB yang tidak ada di DB -->
                <div v-if="filteredVmsInside.filter(v => !v.node || v.node === selectedHost).length > 0 && nodes.length === 0">
                  <button v-for="vm in filteredVmsInside" :key="vm.vmid"
                    @click="selectVmid(String(vm.vmid))"
                    class="w-full text-left px-3 py-2 text-xs rounded-lg flex justify-between items-center transition-colors hover:bg-primary/10 hover:text-primary font-bold text-slate-600 dark:text-slate-400">
                    <span class="truncate">{{ vm.name }}</span>
                    <span class="font-mono text-[10px] opacity-50 ml-2">{{ vm.vmid }}</span>
                  </button>
                </div>
                <p v-if="filteredVmsInside.length === 0 && vmSearchInside" class="px-3 py-4 text-center text-[11px] text-slate-400">
                  Tidak ada VM yang cocok.
                </p>
              </div>
            </div>
          </Transition>
        </div>

        <!-- Dropdown: Time Range -->
        <div class="relative z-[60]">
          <button @click.stop="isTimeOpen = !isTimeOpen; isHostOpen = false; isVmidOpen = false" type="button"
            class="flex items-center gap-2 px-3 py-2 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-sm font-bold text-slate-700 dark:text-slate-300 hover:border-primary/50 transition-all shadow-sm">
            <span class="select-none material-symbols-outlined text-sm text-primary">schedule</span>
            {{ rangeLabel }}
            <span class="select-none material-symbols-outlined text-xs transition-transform" :class="{ 'rotate-180': isTimeOpen }">expand_more</span>
          </button>
          <Transition name="dropdown">
            <div v-if="isTimeOpen" class="absolute right-0 z-[70] mt-2 w-40 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-xl py-1.5">
              <button v-for="opt in [5, 15, 30, 60, 180, 360, 720, 1440]" :key="opt" @click="selectRange(opt)"
                class="w-full text-left px-4 py-2.5 text-xs font-bold transition-colors hover:bg-slate-50 dark:hover:bg-slate-800"
                :class="rangeMinutes === opt ? 'text-primary bg-primary/5' : 'text-slate-600 dark:text-slate-400'">
                {{ opt < 60 ? `${opt} Menit` : `${opt / 60} Jam` }}
              </button>
            </div>
          </Transition>
        </div>

        <div class="w-px h-6 bg-slate-200 dark:bg-slate-700 mx-1 hidden sm:block"></div>

        <!-- Auto refresh -->
        <button @click="autoRefresh = !autoRefresh"
          :class="['flex items-center justify-center min-w-[100px] gap-1.5 px-3 py-2 rounded-xl font-bold text-sm transition-all border',
            autoRefresh ? 'bg-emerald-100 dark:bg-emerald-900/30 text-emerald-700 dark:text-emerald-400 border-emerald-200 dark:border-emerald-800'
            : 'bg-slate-100 dark:bg-slate-800 text-slate-500 border-slate-200 dark:border-slate-700']">
          <span class="select-none material-symbols-outlined text-sm" :class="autoRefresh ? 'animate-spin' : ''">autorenew</span>
          {{ autoRefresh ? `${refreshSeconds}s` : 'Paused' }}
        </button>

        <button @click="refreshAll" :disabled="isLoading"
          class="flex items-center gap-1.5 px-3 py-2 rounded-xl bg-primary hover:bg-blue-700 text-white font-bold text-sm transition-all disabled:opacity-50">
          <span class="select-none material-symbols-outlined text-sm">refresh</span>Refresh
        </button>
      </div>
    </div>

    <!-- Filter badge aktif -->
    <div v-if="selectedHost || selectedVmid" class="flex items-center gap-2 flex-wrap">
      <span class="text-[10px] font-bold text-slate-400 uppercase tracking-widest">Filter aktif:</span>
      <span v-if="selectedHost" class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-primary/10 text-primary">
        🖥️ {{ selectedHost }}
        <button @click="selectHost('')" class="hover:text-red-500 ml-0.5"><span class="select-none material-symbols-outlined text-[11px]">close</span></button>
      </span>
      <span v-if="selectedVmid" class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[11px] font-bold bg-primary/10 text-primary">
        ⚙️ {{ selectedVmLabel }}
        <button @click="selectVmid('')" class="hover:text-red-500 ml-0.5"><span class="select-none material-symbols-outlined text-[11px]">close</span></button>
      </span>
      <button @click="selectHost(''); selectVmid('')" class="text-[11px] text-slate-400 hover:text-red-500 font-bold transition-colors">Reset semua</button>
    </div>

    <!-- Error -->
    <div v-if="errorMsg" class="flex items-center gap-3 p-4 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-2xl">
      <span class="select-none material-symbols-outlined text-red-500">error</span>
      <p class="text-sm text-red-700 dark:text-red-400 font-medium">{{ errorMsg }}</p>
      <button @click="errorMsg = null" class="ml-auto text-red-400 hover:text-red-600"><span class="select-none material-symbols-outlined text-sm">close</span></button>
    </div>

    <!-- Tabs + Search -->
    <div class="flex flex-col md:flex-row md:items-center justify-between gap-3">
      <div class="select-none flex gap-1 p-1 bg-slate-100 dark:bg-slate-800/60 rounded-xl w-fit">
        <button v-for="tab in (['nodes', 'vms', 'network', 'disk'] as const)" :key="tab" @click="activeTab = tab"
          :class="['px-4 py-2 rounded-lg text-sm font-bold capitalize transition-all',
            activeTab === tab ? 'bg-white dark:bg-slate-900 text-primary shadow-sm' : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200']">
          {{ { nodes: '🖥️ Nodes', vms: '⚙️ VM/LXC', network: '🌐 Network', disk: '💾 Disk I/O' }[tab] }}
        </button>
      </div>
      <div class="relative w-full md:w-60">
        <span class="absolute inset-y-0 left-0 pl-3.5 flex items-center text-slate-400"><span class="select-none material-symbols-outlined text-sm">search</span></span>
        <input v-model="searchQuery" @focus="activeTab = 'vms'" type="text" placeholder="Filter VMID di tabel..."
          class="w-full pl-10 pr-4 py-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl text-xs font-bold focus:ring-2 focus:ring-primary/20 focus:border-primary outline-none transition-all dark:text-white" />
      </div>
    </div>

    <!-- TAB: NODES -->
    <div v-if="activeTab === 'nodes'" class="space-y-6">
      <div>
        <h3 class="text-xs font-black text-slate-400 uppercase tracking-widest mb-3">CPU Usage per Node</h3>
        <div v-if="nodeCpuSummary.length === 0" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-10 text-center text-slate-400 text-sm">
          Belum ada data CPU. Pastikan InfluxDB terhubung.
        </div>
        <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <div v-for="node in nodeCpuSummary" :key="node.host"
            class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm hover:shadow-md transition-shadow">
            <div class="flex items-center justify-between mb-4">
              <div class="flex items-center gap-2">
                <div class="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"></div>
                <span class="font-black text-slate-900 dark:text-white text-sm">{{ node.host }}</span>
              </div>
              <span :class="['text-lg font-black', node.cpuPct > 80 ? 'text-red-600' : node.cpuPct > 60 ? 'text-amber-600' : 'text-emerald-600']">{{ node.cpuPct.toFixed(1) }}%</span>
            </div>
            <div class="h-2 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden mb-3">
              <div :class="['h-full rounded-full transition-all duration-700', node.cpuPct > 80 ? 'bg-red-500' : node.cpuPct > 60 ? 'bg-amber-500' : 'bg-emerald-500']" :style="{ width: `${node.cpuPct}%` }"></div>
            </div>
            <div class="text-[10px] text-slate-500 mb-3">Load 1m: <strong class="text-slate-700 dark:text-slate-300">{{ node.avg1.toFixed(2) }}</strong></div>
            <div class="relative h-10 bg-slate-50 dark:bg-slate-800/50 rounded-xl overflow-hidden">
              <svg viewBox="0 0 200 40" class="w-full h-full" preserveAspectRatio="none">
                <defs><linearGradient :id="`cg-${node.host}`" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" :stop-color="node.cpuPct > 80 ? '#ef4444' : '#10b981'" stop-opacity="0.4"/>
                  <stop offset="100%" :stop-color="node.cpuPct > 80 ? '#ef4444' : '#10b981'" stop-opacity="0"/>
                </linearGradient></defs>
                <path v-if="node.sparkline.length > 1" :d="`${buildSparkline(node.sparkline)} V 40 H 0 Z`" :fill="`url(#cg-${node.host})`"/>
                <path v-if="node.sparkline.length > 1" :d="buildSparkline(node.sparkline)" fill="none" :stroke="node.cpuPct > 80 ? '#ef4444' : '#10b981'" stroke-width="1.5" stroke-linecap="round"/>
              </svg>
              <span class="absolute bottom-1 right-2 text-[8px] font-mono text-slate-400">{{ node.sparkline.length }} pts</span>
            </div>
          </div>
        </div>
      </div>

      <div>
        <h3 class="text-xs font-black text-slate-400 uppercase tracking-widest mb-3">Memory Usage per Node</h3>
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <div v-for="node in nodeMemSummary" :key="node.host" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
            <div class="flex items-center justify-between mb-4">
              <span class="font-black text-slate-900 dark:text-white text-sm">{{ node.host }}</span>
              <span :class="['text-lg font-black', node.memPct > 90 ? 'text-red-600' : node.memPct > 70 ? 'text-amber-600' : 'text-blue-600']">{{ node.memPct.toFixed(1) }}%</span>
            </div>
            <div class="mb-2">
              <div class="flex justify-between text-[10px] text-slate-500 mb-1"><span>RAM</span><span>{{ formatBytes(node.used) }} / {{ formatBytes(node.total) }}</span></div>
              <div class="h-2 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                <div :class="['h-full rounded-full transition-all duration-700', node.memPct > 90 ? 'bg-red-500' : node.memPct > 70 ? 'bg-amber-500' : 'bg-blue-500']" :style="{ width: `${node.memPct}%` }"></div>
              </div>
            </div>
            <div class="mb-3">
              <div class="flex justify-between text-[10px] text-slate-500 mb-1"><span>Swap</span><span>{{ formatBytes(node.swapUsed) }} / {{ formatBytes(node.swapTotal) }}</span></div>
              <div class="h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                <div class="h-full bg-violet-400 rounded-full transition-all duration-700" :style="{ width: `${node.swapPct}%` }"></div>
              </div>
            </div>
            <div class="relative h-10 bg-slate-50 dark:bg-slate-800/50 rounded-xl overflow-hidden">
              <svg viewBox="0 0 200 40" class="w-full h-full" preserveAspectRatio="none">
                <defs><linearGradient :id="`mg-${node.host}`" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stop-color="#3b82f6" stop-opacity="0.4"/>
                  <stop offset="100%" stop-color="#3b82f6" stop-opacity="0"/>
                </linearGradient></defs>
                <path v-if="node.sparkline.length > 1" :d="`${buildSparkline(node.sparkline)} V 40 H 0 Z`" :fill="`url(#mg-${node.host})`"/>
                <path v-if="node.sparkline.length > 1" :d="buildSparkline(node.sparkline)" fill="none" stroke="#3b82f6" stroke-width="1.5" stroke-linecap="round"/>
              </svg>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- TAB: VMs -->
    <div v-else-if="activeTab === 'vms'" class="space-y-4">
      <div v-if="vmSystemSummary.length === 0" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-10 text-center text-slate-400 text-sm">Belum ada data VM/LXC.</div>
      <div v-else class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <!-- <div class="px-5 py-3 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between"> -->
          <!-- <span class="text-[11px] font-bold text-slate-500">
            Menampilkan <strong class="text-slate-800 dark:text-slate-200">{{ filteredAndSortedVMs.length }}</strong> dari <strong>{{ vmSystemSummary.length }}</strong> VM/LXC
            <span v-if="vmSystemSummary.length >= DEFAULT_VM_LIMIT" class="text-amber-600 ml-1">(maks. {{ DEFAULT_VM_LIMIT }})</span>
          </span> -->
          <!-- <span v-if="searchQuery" class="text-[10px] text-primary font-bold">Filter: "{{ searchQuery }}"</span> -->
           <div class="px-5 py-3 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between bg-slate-50/50 dark:bg-slate-800/20">
  <div class="flex items-center gap-3">
    <span class="text-[11px] font-bold text-slate-500">
      Menampilkan <strong class="text-slate-800 dark:text-slate-200">{{ paginatedVMs.length }}</strong> dari <strong>{{ filteredAndSortedVMs.length }}</strong>
    </span>
    <select v-model="itemsPerPage" class="bg-transparent text-[10px] font-black text-primary border-none focus:ring-0 cursor-pointer">
      <option :value="5">5 / hal</option>
      <option :value="10">10 / hal</option>
      <option :value="25">25 / hal</option>
    </select>
  </div>

  <div class="flex items-center gap-1">
    <button @click="currentPage--" :disabled="currentPage === 1" 
      class="p-1 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700 disabled:opacity-30 transition-all">
      <span class="select-none material-symbols-outlined text-sm">chevron_left</span>
    </button>
    
    <span class="text-[10px] font-black px-2 text-slate-400">
      HAL <span class="text-primary">{{ currentPage }}</span> / {{ totalPages || 1 }}
    </span>

    <button @click="currentPage++" :disabled="currentPage >= totalPages" 
      class="p-1 rounded-lg hover:bg-slate-200 dark:hover:bg-slate-700 disabled:opacity-30 transition-all">
      <span class="select-none material-symbols-outlined text-sm">chevron_right</span>
    </button>
  </div>
</div>
        </div>
        <table class="w-full text-left">
          <thead>
            <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
              <th v-for="head in [{label:'VMID',key:'vmid'},{label:'CPU %',key:'cpuPct'},{label:'RAM',key:'mem'},{label:'Disk',key:'disk'},{label:'Network I/O',key:'netin'}]"
                :key="head.key" @click="toggleSort(head.key)"
                class="select-none px-5 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest cursor-pointer hover:text-primary transition-colors group">
                <div class="flex items-center gap-1">
                  {{ head.label }}
                  <span class="select-none material-symbols-outlined text-[12px] opacity-0 group-hover:opacity-100 transition-opacity" :class="{ 'opacity-100 text-primary': sortKey === head.key }">
                    {{ sortKey === head.key ? (sortOrder === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>
              <th class="px-5 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">CPU Trend</th>
              <th class="px-5 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">RAM Trend</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="vm in paginatedVMs" :key="vm.vmid"
              class="hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors cursor-pointer" 

              >
              <!--               @click="selectVmid(vm.vmid)" -->
              <td class="px-5 py-4">
                <div class="flex items-center gap-2">
                  <div :class="['w-2 h-2 rounded-full flex-shrink-0 animate-pulse', vm.cpuPct > 80 ? 'bg-red-500' : 'bg-emerald-500']"></div>
                  <span class="font-black text-slate-900 dark:text-white text-sm font-mono">{{ vm.vmid }}</span>
                  <span class="text-[10px] font-bold px-1 py-0.5 rounded"
                    :class="vm.object === 'lxc' ? 'bg-violet-100 text-violet-700 dark:bg-violet-900/30 dark:text-violet-400' : 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400'">
                    {{ vm.object || 'VM' }}
                  </span>
                </div>
              </td>
              <td class="px-5 py-4">
                <div class="flex items-center gap-2">
                  <div class="w-16 h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                    <div :class="['h-full rounded-full', vm.cpuPct > 80 ? 'bg-red-500' : vm.cpuPct > 60 ? 'bg-amber-500' : 'bg-emerald-500']" :style="{ width: `${vm.cpuPct}%` }"></div>
                  </div>
                  <span :class="['text-xs font-black', vm.cpuPct > 80 ? 'text-red-600' : vm.cpuPct > 60 ? 'text-amber-600' : 'text-emerald-600']">{{ vm.cpuPct.toFixed(1) }}%</span>
                </div>
              </td>
              <td class="px-5 py-4">
                <div class="text-xs space-y-1">
                  <div class="flex items-center gap-2">
                    <div class="w-16 h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                      <div class="h-full bg-blue-500 rounded-full" :style="{ width: `${pct(vm.mem, vm.maxmem)}%` }"></div>
                    </div>
                    <span class="font-bold text-slate-600 dark:text-slate-400">{{ pct(vm.mem, vm.maxmem).toFixed(0) }}%</span>
                  </div>
                  <span class="text-[10px] font-mono text-slate-400">{{ formatBytes(vm.mem) }} / {{ formatBytes(vm.maxmem) }}</span>
                </div>
              </td>
              <td class="px-5 py-4">
                <div v-if="vm.object === 'lxc' || vm.disk > 0" class="text-xs space-y-1">
                  <div class="flex items-center gap-2">
                    <div class="w-16 h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                      <div class="h-full bg-violet-500 rounded-full" :style="{ width: `${pct(vm.disk, vm.maxdisk)}%` }"></div>
                    </div>
                    <span class="font-bold text-slate-600 dark:text-slate-400">{{ pct(vm.disk, vm.maxdisk).toFixed(0) }}%</span>
                  </div>
                  <span class="text-[10px] text-slate-400 font-mono">{{ formatBytes(vm.disk) }} / {{ formatBytes(vm.maxdisk) }}</span>
                </div>
                <div v-else class="text-slate-400 opacity-60">
                  <span class="text-[10px] font-black uppercase">No Data</span>
                  <span class="block text-[9px] italic">Guest Agent required</span>
                </div>
              </td>
              <td class="px-5 py-4">
                <div class="text-[10px] font-mono space-y-0.5">
                  <div class="flex items-center gap-1 text-emerald-600 dark:text-emerald-400"><span class="select-none material-symbols-outlined text-[10px]">arrow_downward</span>{{ formatBytes(vm.netin) }}/s</div>
                  <div class="flex items-center gap-1 text-blue-600 dark:text-blue-400"><span class="select-none material-symbols-outlined text-[10px]">arrow_upward</span>{{ formatBytes(vm.netout) }}/s</div>
                </div>
              </td>
              <td class="px-5 py-4"><svg viewBox="0 0 80 24" class="w-20 h-6"><path v-if="vm.cpuSpark.length > 1" :d="buildSparkline(vm.cpuSpark, 80, 24)" fill="none" stroke="#10b981" stroke-width="1.5" stroke-linecap="round"/></svg></td>
              <td class="px-5 py-4"><svg viewBox="0 0 80 24" class="w-20 h-6"><path v-if="vm.memSpark.length > 1" :d="buildSparkline(vm.memSpark, 80, 24)" fill="none" stroke="#3b82f6" stroke-width="1.5" stroke-linecap="round"/></svg></td>
            </tr>
          </tbody>
        </table>

        <div class="px-5 py-4 border-t border-slate-100 dark:border-slate-800 flex items-center justify-center bg-slate-50/30 dark:bg-slate-800/10">
  <div class="flex items-center gap-2">
    <button @click="currentPage = 1" :disabled="currentPage === 1" 
      class="w-8 h-8 flex items-center justify-center rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-white dark:hover:bg-slate-800 disabled:opacity-30 transition-all">
      <span class="select-none material-symbols-outlined text-sm">first_page</span>
    </button>

    <div class="flex items-center gap-1 mx-2">
      <button v-for="p in totalPages" :key="p" 
        @click="currentPage = p"
        v-show="Math.abs(p - currentPage) <= 1 || p === 1 || p === totalPages"
        :class="['w-8 h-8 rounded-xl text-xs font-black transition-all', 
          currentPage === p ? 'bg-primary text-white shadow-lg shadow-primary/30' : 'hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-500']"
      >
        {{ p }}
      </button>
    </div>

    <button @click="currentPage = totalPages" :disabled="currentPage >= totalPages" 
      class="w-8 h-8 flex items-center justify-center rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-white dark:hover:bg-slate-800 disabled:opacity-30 transition-all">
      <span class="select-none material-symbols-outlined text-sm">last_page</span>
    </button>
  </div>
</div>
      </div>

      <div v-if="balloonData.length > 0 && selectedVmid" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm">
        <h3 class="text-xs font-black text-slate-400 uppercase tracking-widest mb-4">Balloon Memory — VMID {{ selectedVmid }}</h3>
        <div class="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div v-for="field in ['actual', 'total_mem', 'free_mem', 'mem_swapped_in']" :key="field" class="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl">
            <p class="text-[10px] font-bold text-slate-400 uppercase mb-1">{{ field.replace(/_/g, ' ') }}</p>
            <p class="text-sm font-black text-slate-900 dark:text-white font-mono">{{ formatBytes(latestValue(balloonData, field)) }}</p>
          </div>
        </div>
      </div>


    <!-- TAB: NETWORK -->
    <div v-else-if="activeTab === 'network'" class="space-y-4">
      <div v-if="Object.keys(netSummary).length === 0" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-10 text-center text-slate-400 text-sm">Belum ada data network.</div>
      <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div v-for="(fieldData, field) in netSummary" :key="field" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
          <div class="flex items-center justify-between mb-3">
            <h4 class="text-xs font-black text-slate-700 dark:text-slate-300 uppercase tracking-wide">{{ field }}</h4>
            <span class="text-sm font-black text-primary font-mono">{{ formatBytes(fieldData.values[fieldData.values.length - 1] ?? 0) }}/s</span>
          </div>
          <div class="relative h-16 bg-slate-50 dark:bg-slate-800/50 rounded-xl overflow-hidden">
            <svg viewBox="0 0 300 60" class="w-full h-full" preserveAspectRatio="none">
              <defs><linearGradient :id="`ng-${field}`" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="#3b82f6" stop-opacity="0.3"/><stop offset="100%" stop-color="#3b82f6" stop-opacity="0"/></linearGradient></defs>
              <path v-if="fieldData.values.length > 1" :d="`${buildSparkline(fieldData.values, 300, 60)} V 60 H 0 Z`" :fill="`url(#ng-${field})`"/>
              <path v-if="fieldData.values.length > 1" :d="buildSparkline(fieldData.values, 300, 60)" fill="none" stroke="#3b82f6" stroke-width="2" stroke-linecap="round"/>
            </svg>
            <div class="absolute bottom-1 left-2 right-2 flex justify-between text-[9px] font-mono text-slate-400">
              <span v-if="fieldData.times[0]">{{ formatTime(fieldData.times[0]) }}</span>
              <span v-if="fieldData.times[fieldData.times.length - 1]">{{ formatTime(fieldData.times[fieldData.times.length - 1]!) }}</span>
            </div>
          </div>
          <div class="flex gap-4 mt-3 text-[10px] text-slate-500">
            <span>Min: <strong class="font-mono">{{ formatBytes(Math.min(...fieldData.values)) }}</strong></span>
            <span>Max: <strong class="font-mono">{{ formatBytes(Math.max(...fieldData.values)) }}</strong></span>
            <span>Avg: <strong class="font-mono">{{ formatBytes(fieldData.values.reduce((a,b)=>a+b,0)/fieldData.values.length) }}</strong></span>
          </div>
        </div>
      </div>
    </div>

    <!-- TAB: DISK I/O -->
    <div v-else-if="activeTab === 'disk'" class="space-y-4">
      <div v-if="Object.keys(diskSummary).length === 0" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-10 text-center text-slate-400 text-sm">Belum ada data disk I/O.</div>
      <div v-else class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div v-for="(fieldData, field) in diskSummary" :key="field" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-5 shadow-sm">
          <div class="flex items-center justify-between mb-3">
            <div class="flex items-center gap-2">
              <span :class="['material-symbols-outlined text-sm', String(field).includes('wr') ? 'text-amber-500' : 'text-emerald-500']">{{ String(field).includes('wr') ? 'upload' : 'download' }}</span>
              <h4 class="text-xs font-black text-slate-700 dark:text-slate-300 uppercase tracking-wide">{{ field }}</h4>
            </div>
            <span :class="['text-sm font-black font-mono', String(field).includes('wr') ? 'text-amber-600' : 'text-emerald-600']">
              {{ String(field).includes('bytes') ? formatBytes(fieldData.values[fieldData.values.length - 1] ?? 0) : `${(fieldData.values[fieldData.values.length - 1] ?? 0).toFixed(0)} ops/s` }}
            </span>
          </div>
          <div class="relative h-16 bg-slate-50 dark:bg-slate-800/50 rounded-xl overflow-hidden">
            <svg viewBox="0 0 300 60" class="w-full h-full" preserveAspectRatio="none">
              <defs><linearGradient :id="`dg-${field}`" x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" :stop-color="String(field).includes('wr') ? '#f59e0b' : '#10b981'" stop-opacity="0.3"/>
                <stop offset="100%" :stop-color="String(field).includes('wr') ? '#f59e0b' : '#10b981'" stop-opacity="0"/>
              </linearGradient></defs>
              <path v-if="fieldData.values.length > 1" :d="`${buildSparkline(fieldData.values, 300, 60)} V 60 H 0 Z`" :fill="`url(#dg-${field})`"/>
              <path v-if="fieldData.values.length > 1" :d="buildSparkline(fieldData.values, 300, 60)" fill="none" :stroke="String(field).includes('wr') ? '#f59e0b' : '#10b981'" stroke-width="2" stroke-linecap="round"/>
            </svg>
            <div class="absolute bottom-1 left-2 right-2 flex justify-between text-[9px] font-mono text-slate-400">
              <span v-if="fieldData.times[0]">{{ formatTime(fieldData.times[0]) }}</span>
              <span v-if="fieldData.times[fieldData.times.length - 1]">{{ formatTime(fieldData.times[fieldData.times.length - 1]!) }}</span>
            </div>
          </div>
          <div class="flex gap-4 mt-3 text-[10px] text-slate-500">
            <span>Min: <strong class="font-mono">{{ String(field).includes('bytes') ? formatBytes(Math.min(...fieldData.values)) : Math.min(...fieldData.values).toFixed(0) }}</strong></span>
            <span>Max: <strong class="font-mono">{{ String(field).includes('bytes') ? formatBytes(Math.max(...fieldData.values)) : Math.max(...fieldData.values).toFixed(0) }}</strong></span>
          </div>
        </div>
      </div>
    </div>

    <!-- Footer -->
    <div class="flex items-center justify-between text-[10px] text-slate-400 font-mono pt-2 border-t border-slate-100 dark:border-slate-800">
      <span>InfluxDB · bucket: <strong>proxmox</strong> · org: <strong>proxmox</strong></span>
      <span v-if="lastUpdated">Last sync: {{ lastUpdated.toLocaleString('id-ID') }}</span>
    </div>
  </div>
</template>

<style scoped>
.dropdown-enter-active { transition: all 0.15s cubic-bezier(0.34, 1.56, 0.64, 1); }
.dropdown-leave-active { transition: all 0.1s ease-in; }
.dropdown-enter-from, .dropdown-leave-to { opacity: 0; transform: translateY(-6px) scale(0.97); }
</style>