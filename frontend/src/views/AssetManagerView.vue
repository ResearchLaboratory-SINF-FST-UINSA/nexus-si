<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

// ─────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────

interface NetworkInterface {
  id: string
  ip_kampus: string | null
  ip_privat: string | null
  ip_tailscale: string | null
  tailscale_hostname: string | null
  updated_at: string
}

interface Asset {
  id: string
  owner_id: string
  asset_type: 'virtual_machine' | 'lxc' | 'physical_node'
  hostname: string
  description: string | null
  status: 'online' | 'offline' | 'provisioning' | 'error'
  mac_address: string | null
  proxmox_node: string | null
  location: string | null
  tags: string | null
  vmid: number | null
  cpu_cores: number | null
  ram_mb: number | null
  disk_gb: number | null
  os_template: string | null
  created_at: string
  updated_at: string
  network_interface: NetworkInterface | null
}

interface ProxmoxNode {
  node: string
  status: string
  cpu: number | null
  maxcpu: number | null
  mem: number | null
  maxmem: number | null
  uptime: number | null
}

interface PowerSchedule {
  id: string
  name: string
  asset_ids: string[]
  action: string
  cron_expression: string
  is_active: boolean
  last_run: string | null
  next_run: string | null
  created_at: string
}

type PowerAction = 'wake_up' | 'start' | 'stop' | 'reboot' | 'reset' | 'suspend' | 'shutdown'
type ModalType = 'add-asset' | 'edit-network' | 'power-confirm' | 'bulk-power' | 'add-schedule' | 'sync-confirm' | null

// ─────────────────────────────────────────────
// API
// ─────────────────────────────────────────────

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
  headers: { 'Content-Type': 'application/json' },
})
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// ─────────────────────────────────────────────
// State
// ─────────────────────────────────────────────

const assets = ref<Asset[]>([])
const proxmoxNodes = ref<ProxmoxNode[]>([])
const schedules = ref<PowerSchedule[]>([])
const selectedAssets = ref<Set<string>>(new Set())

const isLoading = ref(false)
const isSyncing = ref(false)
const isSubmitting = ref(false)
const successMsg = ref<string | null>(null)
const errorMsg = ref<string | null>(null)

const activeTab = ref<'assets' | 'nodes' | 'schedules'>('assets')
const activeModal = ref<ModalType>(null)
const filterType = ref<string>('all')
const filterStatus = ref<string>('all')
const searchQuery = ref('')

// ─────────────────────────────────────────────
// Sorting
// ─────────────────────────────────────────────

// type SortKey = 'hostname' | 'asset_type' | 'status' | 'proxmox_node' | 'cpu_cores' | 'ram_mb'
// const sortKey = ref<SortKey>('hostname')
// const sortDir = ref<'asc' | 'desc'>('asc')

// function setSort(key: SortKey) {
//   if (sortKey.value === key) {
//     sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
//   } else {
//     sortKey.value = key
//     sortDir.value = 'asc'
//   }
// }
// const sortKey = ref('hostname')
// const sortDir = ref<'asc' | 'desc'>('asc')

// const setSort = (key: string) => {
//   if (sortKey.value === key) {
//     sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
//   } else {
//     sortKey.value = key
//     sortDir.value = 'asc'
//   }
// }
// 1. Definisikan tipe kunci yang valid untuk sorting
type SortKey = 'hostname' | 'network' | 'cpu_cores' | 'ram_mb' | 'disk_gb' | 'tags' | 'status'

const sortKey = ref<SortKey>('hostname')
const sortDir = ref<'asc' | 'desc'>('asc')

// 2. Fungsi setSort tunggal
function setSort(key: SortKey) {
  if (sortKey.value === key) {
    sortDir.value = sortDir.value === 'asc' ? 'desc' : 'asc'
  } else {
    sortKey.value = key
    sortDir.value = 'asc'
  }
}

// ─────────────────────────────────────────────
// Tags
// ─────────────────────────────────────────────

const editingTagsAsset = ref<Asset | null>(null)
const tagInput = ref('')

function parseTags(tags: string | null): string[] {
  if (!tags) return []
  return tags.split(',').map(t => t.trim()).filter(Boolean)
}

function openTagsEditor(asset: Asset) {
  editingTagsAsset.value = asset
  tagInput.value = ''
}

function closeTagsEditor() {
  editingTagsAsset.value = null
  tagInput.value = ''
}

async function addTag(asset: Asset, tag: string) {
  const trimmed = tag.trim().toLowerCase()
  if (!trimmed) return
  const current = parseTags(asset.tags)
  if (current.includes(trimmed)) return
  const newTags = [...current, trimmed].join(',')
  await saveAssetTags(asset, newTags)
}

async function removeTag(asset: Asset, tag: string) {
  const newTags = parseTags(asset.tags).filter(t => t !== tag).join(',')
  await saveAssetTags(asset, newTags)
}

// async function saveAssetTags(asset: Asset, tags: string) {
//   try {
//     // Simpan via PATCH network atau endpoint khusus — gunakan update_asset_network
//     // Karena tidak ada endpoint PATCH /assets/{id}/tags, kita update via PATCH general
//     // Untuk sementara update lokal dulu
//     const idx = assets.value.findIndex(a => a.id === asset.id)
//     if (idx !== -1) assets.value[idx]!.tags = tags || null
//     // TODO: tambah endpoint PATCH /api/v1/assets/{id} untuk update tags
//     notify('Tags diperbarui.')
//   } catch (e: any) {
//     notify('Gagal update tags.', 'error')
//   }
// }

// async function saveAssetTags(asset: Asset, tags: string) {
//   try {
//     await api.patch(`/api/v1/assets/${asset.id}`, { tags: tags || null })
//     const idx = assets.value.findIndex(a => a.id === asset.id)
//     if (idx !== -1) assets.value[idx]!.tags = tags || null
//     notify('Tags diperbarui.')
//   } catch (e: any) {
//     notify('Gagal update tags.', 'error')
//   }
// }
async function saveAssetTags(asset: Asset, newTagsValue: string) {
  const token = localStorage.getItem('auth_token')
  try {
    const res = await fetch(`https://api-nexus.61262.online/api/v1/assets/${asset.id}`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({ tags: newTagsValue })
    })

    if (!res.ok) throw new Error('Gagal menyimpan tag')

    // PENTING: Update state lokal agar UI langsung berubah
    asset.tags = newTagsValue
    
    // Opsional: Tutup editor setelah berhasil
    closeTagsEditor()
  } catch (err) {
    console.error(err)
    // Kamu bisa tambahkan errorMsg.value = "Gagal simpan tag" di sini
  }
}

// async function handleTagInputKeydown(e: KeyboardEvent, asset: Asset) {
//   if (e.key === 'Enter' || e.key === ',') {
//     e.preventDefault()
//     await addTag(asset, tagInput.value.replace(',', ''))
//     tagInput.value = ''
//   }
// }
// function handleTagInputKeydown(event: KeyboardEvent, asset: Asset) {
//   if (event.key === 'Enter') {
//     addTag(asset, tagInput.value)
//     tagInput.value = ''
//   } else if (event.key === 'Escape') {
//     closeTagsEditor()
//   }
// }

async function handleTagInputKeydown(event: KeyboardEvent, asset: Asset) {
  // Simpan jika tekan Enter atau Koma
  if (event.key === 'Enter' || event.key === ',') {
    event.preventDefault() // Mencegah karakter koma masuk ke input
    
    const value = tagInput.value.trim().replace(/,/g, '')
    if (value) {
      await addTag(asset, value)
      tagInput.value = '' // Reset input setelah sukses
    }
  } 
  // Batal jika tekan Escape
  else if (event.key === 'Escape') {
    closeTagsEditor()
  }
}

// Power action target
const powerTarget = ref<{ asset: Asset; action: PowerAction } | null>(null)
const bulkAction = ref<PowerAction>('wake_up')

// Form: Add Asset
const formAsset = ref({
  asset_type: 'virtual_machine',
  hostname: '',
  description: '',
  mac_address: '',
  proxmox_node: '',
  location: '',
  vmid: null as number | null,
  cpu_cores: 2,
  ram_mb: 2048,
  disk_gb: 20,
  os_template: 'ubuntu-24.04',
  cloud_init_user: 'ubuntu',
  tags: '',
})

// Form: Edit Network
const formNetwork = ref({
  asset_id: '',
  hostname: '',
  ip_kampus: '',
  ip_privat: '',
  ip_tailscale: '',
  tailscale_hostname: '',
})

// Form: Schedule
const formSchedule = ref({
  name: '',
  asset_ids: [] as string[],
  action: 'wake_up',
  cron_expression: '0 7 * * 1-5',
  is_active: true,
})

// Polling interval
let pollInterval: ReturnType<typeof setInterval> | null = null

// ─────────────────────────────────────────────
// Computed
// ─────────────────────────────────────────────

// const filteredAssets = computed(() => {
//   return assets.value.filter(a => {
//     const matchType = filterType.value === 'all' || a.asset_type === filterType.value
//     const matchStatus = filterStatus.value === 'all' || a.status === filterStatus.value
//     const matchSearch = !searchQuery.value ||
//       a.hostname.toLowerCase().includes(searchQuery.value.toLowerCase()) ||
//       (a.proxmox_node ?? '').toLowerCase().includes(searchQuery.value.toLowerCase())
//     return matchType && matchStatus && matchSearch
//   })
// })

// const filteredAssets = computed(() => {
//   const filtered = assets.value.filter(a => {
//     const matchType = filterType.value === 'all' || a.asset_type === filterType.value
//     const matchStatus = filterStatus.value === 'all' || a.status === filterStatus.value
//     const matchSearch = !searchQuery.value ||
//       a.hostname.toLowerCase().includes(searchQuery.value.toLowerCase()) ||
//       (a.proxmox_node ?? '').toLowerCase().includes(searchQuery.value.toLowerCase()) ||
//       parseTags(a.tags).some(t => t.includes(searchQuery.value.toLowerCase()))
//     return matchType && matchStatus && matchSearch
//   })

//   return [...filtered].sort((a, b) => {
//     let valA: any = a[sortKey.value]
//     let valB: any = b[sortKey.value]
//     if (valA == null) valA = ''
//     if (valB == null) valB = ''
//     if (typeof valA === 'string') valA = valA.toLowerCase()
//     if (typeof valB === 'string') valB = valB.toLowerCase()
//     if (valA < valB) return sortDir.value === 'asc' ? -1 : 1
//     if (valA > valB) return sortDir.value === 'asc' ? 1 : -1
//     return 0
//   })
// })

const filteredAssets = computed(() => {
  // --- Filter Logic ---
  const filtered = assets.value.filter(a => {
    const matchType = filterType.value === 'all' || a.asset_type === filterType.value
    const matchStatus = filterStatus.value === 'all' || a.status === filterStatus.value
    const matchSearch = !searchQuery.value ||
      a.hostname.toLowerCase().includes(searchQuery.value.toLowerCase()) ||
      (a.proxmox_node ?? '').toLowerCase().includes(searchQuery.value.toLowerCase()) ||
      parseTags(a.tags).some(t => t.includes(searchQuery.value.toLowerCase()))
    return matchType && matchStatus && matchSearch
  })

  // --- Sort Logic ---
  return [...filtered].sort((a, b) => {
    let modifier = sortDir.value === 'asc' ? 1 : -1
    let valA: any
    let valB: any

    // Handling khusus untuk kolom yang datanya bersarang (nested)
    if (sortKey.value === 'network') {
      valA = a.network_interface?.ip_kampus || ''
      valB = b.network_interface?.ip_kampus || ''
    } else if (sortKey.value === 'tags') {
      valA = a.tags || ''
      valB = b.tags || ''
    } else {
      // Untuk kolom standar (hostname, status, cpu_cores, dll)
      valA = a[sortKey.value as keyof Asset] ?? ''
      valB = b[sortKey.value as keyof Asset] ?? ''
    }

    // Normalisasi string untuk perbandingan
    if (typeof valA === 'string') valA = valA.toLowerCase()
    if (typeof valB === 'string') valB = valB.toLowerCase()

    if (valA < valB) return -1 * modifier
    if (valA > valB) return 1 * modifier
    return 0
  })
})

const stats = computed(() => ({
  total: assets.value.length,
  online: assets.value.filter(a => a.status === 'online').length,
  offline: assets.value.filter(a => a.status === 'offline').length,
  provisioning: assets.value.filter(a => a.status === 'provisioning').length,
  vms: assets.value.filter(a => a.asset_type === 'virtual_machine').length,
  lxc: assets.value.filter(a => a.asset_type === 'lxc').length,
  physical: assets.value.filter(a => a.asset_type === 'physical_node').length,
}))

const allSelected = computed(() =>
  filteredAssets.value.length > 0 &&
  filteredAssets.value.every(a => selectedAssets.value.has(a.id))
)

// ─────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────

function notify(msg: string, type: 'success' | 'error' = 'success') {
  if (type === 'success') {
    successMsg.value = msg
    setTimeout(() => successMsg.value = null, 3500)
  } else {
    errorMsg.value = msg
    setTimeout(() => errorMsg.value = null, 4500)
  }
}

function formatBytes(bytes: number | null): string {
  if (!bytes) return '—'
  const gb = bytes / 1024 / 1024 / 1024
  return gb >= 1 ? `${gb.toFixed(1)} GB` : `${(bytes / 1024 / 1024).toFixed(0)} MB`
}

function formatUptime(seconds: number | null): string {
  if (!seconds) return '—'
  const d = Math.floor(seconds / 86400)
  const h = Math.floor((seconds % 86400) / 3600)
  if (d > 0) return `${d}d ${h}h`
  return `${h}h`
}

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString('id-ID', { day: '2-digit', month: 'short', year: 'numeric' })
}

function openModal(type: ModalType) {
  activeModal.value = type
  errorMsg.value = null
}

function closeModal() {
  activeModal.value = null
  powerTarget.value = null
  errorMsg.value = null
  formAsset.value = {
    asset_type: 'virtual_machine', hostname: '', description: '',
    mac_address: '', proxmox_node: '', location: '',
    vmid: null, cpu_cores: 2, ram_mb: 2048, disk_gb: 20,
    os_template: 'ubuntu-24.04', cloud_init_user: 'ubuntu', tags: '',
  }
}

function toggleSelectAll() {
  if (allSelected.value) {
    selectedAssets.value.clear()
  } else {
    filteredAssets.value.forEach(a => selectedAssets.value.add(a.id))
  }
  selectedAssets.value = new Set(selectedAssets.value)
}

function toggleSelect(id: string) {
  if (selectedAssets.value.has(id)) {
    selectedAssets.value.delete(id)
  } else {
    selectedAssets.value.add(id)
  }
  selectedAssets.value = new Set(selectedAssets.value)
}

const assetTypeIcon: Record<string, string> = {
  virtual_machine: 'computer',
  lxc: 'deployed_code',
  physical_node: 'dns',
}

const assetTypeLabel: Record<string, string> = {
  virtual_machine: 'VM',
  lxc: 'LXC',
  physical_node: 'Physical',
}

const statusConfig: Record<string, { label: string; dot: string; badge: string }> = {
  online: { label: 'Online', dot: 'bg-emerald-500 animate-pulse', badge: 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400' },
  offline: { label: 'Offline', dot: 'bg-slate-400', badge: 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400' },
  provisioning: { label: 'Booting', dot: 'bg-amber-500 animate-pulse', badge: 'bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-400' },
  error: { label: 'Error', dot: 'bg-red-500 animate-pulse', badge: 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400' },
}

// ─────────────────────────────────────────────
// API — Assets
// ─────────────────────────────────────────────

async function fetchAssets() {
  isLoading.value = true
  try {
    const { data } = await api.get<Asset[]>('/api/v1/assets')
    assets.value = data
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal memuat data aset.', 'error')
  } finally {
    isLoading.value = false
  }
}

async function createAsset() {
  isSubmitting.value = true
  try {
    const payload = {
      ...formAsset.value,
      vmid: formAsset.value.vmid || undefined,
      mac_address: formAsset.value.mac_address || undefined,
      proxmox_node: formAsset.value.proxmox_node || undefined,
      location: formAsset.value.location || undefined,
      description: formAsset.value.description || undefined,
      tags: formAsset.value.tags || undefined,
    }
    const { data } = await api.post<Asset>('/api/v1/assets', payload)
    assets.value.unshift(data)
    closeModal()
    notify(`Aset '${data.hostname}' berhasil ditambahkan.`)
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal menambah aset.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

async function deleteAsset(asset: Asset) {
  if (!confirm(`Hapus aset '${asset.hostname}'? Aksi ini tidak bisa dibatalkan.`)) return
  try {
    await api.delete(`/api/v1/assets/${asset.id}`)
    assets.value = assets.value.filter(a => a.id !== asset.id)
    notify(`Aset '${asset.hostname}' dihapus.`)
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal menghapus aset.', 'error')
  }
}

// ─────────────────────────────────────────────
// API — Network
// ─────────────────────────────────────────────

function openEditNetwork(asset: Asset) {
  formNetwork.value = {
    asset_id: asset.id,
    hostname: asset.hostname,
    ip_kampus: asset.network_interface?.ip_kampus ?? '',
    ip_privat: asset.network_interface?.ip_privat ?? '',
    ip_tailscale: asset.network_interface?.ip_tailscale ?? '',
    tailscale_hostname: asset.network_interface?.tailscale_hostname ?? '',
  }
  openModal('edit-network')
}

async function updateNetwork() {
  isSubmitting.value = true
  try {
    const payload = {
      ip_kampus: formNetwork.value.ip_kampus || undefined,
      ip_privat: formNetwork.value.ip_privat || undefined,
      ip_tailscale: formNetwork.value.ip_tailscale || undefined,
      tailscale_hostname: formNetwork.value.tailscale_hostname || undefined,
    }
    const { data } = await api.patch(`/api/v1/assets/${formNetwork.value.asset_id}/network`, payload)
    const idx = assets.value.findIndex(a => a.id === formNetwork.value.asset_id)
    if (idx !== -1) assets.value[idx]!.network_interface = data
    closeModal()
    notify('Network interface berhasil diperbarui.')
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal update network.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

// ─────────────────────────────────────────────
// API — Power Management
// ─────────────────────────────────────────────

function confirmPower(asset: Asset, action: PowerAction) {
  powerTarget.value = { asset, action }
  openModal('power-confirm')
}

async function executePower() {
  if (!powerTarget.value) return
  const { asset, action } = powerTarget.value
  isSubmitting.value = true
  try {
    const { data } = await api.post(`/api/v1/assets/${asset.id}/power`, {
      action,
      confirm: ['stop', 'reboot', 'shutdown'].includes(action),
    })
    // Update status lokal
    const idx = assets.value.findIndex(a => a.id === asset.id)
    if (idx !== -1) {
      if (action === 'wake_up' || action === 'start') assets.value[idx]!.status = 'provisioning'
      else if (action === 'stop' || action === 'shutdown') assets.value[idx]!.status = 'offline'
    }
    closeModal()
    notify(data.message)
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal eksekusi power action.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

async function executeBulkPower() {
  if (selectedAssets.value.size === 0) {
    notify('Pilih minimal 1 aset dulu.', 'error')
    return
  }
  isSubmitting.value = true
  try {
    const { data } = await api.post('/api/v1/power/bulk', {
      asset_ids: Array.from(selectedAssets.value),
      action: bulkAction.value,
      confirm: ['stop', 'reboot', 'shutdown'].includes(bulkAction.value),
    })  // ← tidak ada argumen ketiga { params: ... }
    closeModal()
    selectedAssets.value.clear()
    selectedAssets.value = new Set(selectedAssets.value)
    notify(data.message)
    await fetchAssets()
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Bulk action gagal.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

// ─────────────────────────────────────────────
// API — Proxmox
// ─────────────────────────────────────────────

async function fetchProxmoxNodes() {
  try {
    const { data } = await api.get<ProxmoxNode[]>('/api/v1/proxmox/nodes')
    proxmoxNodes.value = data
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal memuat Proxmox nodes.', 'error')
  }
}

async function syncProxmox() {
  isSyncing.value = true
  try {
    const { data } = await api.post('/api/v1/proxmox/sync')
    closeModal()
    notify(data.message + ' ' + (data.detail ?? ''))
    await fetchAssets()
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Sync gagal.', 'error')
  } finally {
    isSyncing.value = false
  }
}

// ─────────────────────────────────────────────
// API — Schedules
// ─────────────────────────────────────────────

async function fetchSchedules() {
  try {
    const { data } = await api.get<PowerSchedule[]>('/api/v1/power/schedules')
    schedules.value = data
  } catch (e: any) {
    // silent
  }
}

async function createSchedule() {
  isSubmitting.value = true
  try {
    const { data } = await api.post('/api/v1/power/schedules', {
      ...formSchedule.value,
      asset_ids: formSchedule.value.asset_ids.length
        ? formSchedule.value.asset_ids
        : Array.from(selectedAssets.value),
    })
    closeModal()
    notify(data.message)
    await fetchSchedules()
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal membuat jadwal.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

async function deleteSchedule(id: string, name: string) {
  if (!confirm(`Hapus jadwal '${name}'?`)) return
  try {
    await api.delete(`/api/v1/power/schedules/${id}`)
    schedules.value = schedules.value.filter(s => s.id !== id)
    notify(`Jadwal '${name}' dihapus.`)
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal hapus jadwal.', 'error')
  }
}

// ─────────────────────────────────────────────
// Lifecycle
// ─────────────────────────────────────────────

onMounted(async () => {
  await Promise.all([fetchAssets(), fetchProxmoxNodes(), fetchSchedules()])
  // Poll status tiap 30 detik
  pollInterval = setInterval(fetchAssets, 30000)
})

onUnmounted(() => {
  if (pollInterval) clearInterval(pollInterval)
})
</script>

<template>
  <div class="p-6">
<!-- <div class="max-w-7xl mx-auto px-1"></div> -->
    <!-- ── Toast ─────────────────────────────── -->
    <Transition name="toast">
      <div v-if="successMsg" class="fixed top-6 right-6 z-[100] flex items-center gap-3 px-5 py-3.5 bg-emerald-600 text-white rounded-2xl shadow-2xl font-semibold text-sm">
        <span class="select-none material-symbols-outlined text-base">check_circle</span>{{ successMsg }}
      </div>
    </Transition>
    <Transition name="toast">
      <div v-if="errorMsg && !activeModal" class="fixed top-6 right-6 z-[100] flex items-center gap-3 px-5 py-3.5 bg-red-600 text-white rounded-2xl shadow-2xl font-semibold text-sm">
        <span class="select-none material-symbols-outlined text-base">error</span>{{ errorMsg }}
      </div>
    </Transition>

    <!-- ── Header ────────────────────────────── -->
    <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-8">
      <div>
        <div class="flex items-center gap-3 mb-1">
          <div class="w-9 h-9 rounded-xl bg-primary/10 dark:bg-blue-900/40 flex items-center justify-center">
            <span class="select-none material-symbols-outlined text-primary text-lg">dns</span>
          </div>
          <h2 class="text-2xl font-black tracking-tight text-slate-900 dark:text-white">Asset Management</h2>
        </div>
        <p class="text-slate-500 dark:text-slate-400 text-sm ml-12">Inventaris & kendali penuh VM, LXC, dan Physical Node infrastruktur prodi.</p>
      </div>
      <div class="flex gap-2 ml-12 sm:ml-0 flex-wrap">
        <!-- Bulk action jika ada yang dipilih -->
        <div v-if="selectedAssets.size > 0" class="flex items-center gap-2">
          <span class="text-xs font-bold text-primary bg-primary/10 px-3 py-1.5 rounded-lg">
            {{ selectedAssets.size }} dipilih
          </span>
          <button @click="openModal('bulk-power')"
            class="flex items-center gap-1.5 px-3 py-2.5 bg-amber-500 hover:bg-amber-600 text-white rounded-xl font-bold text-sm transition-all">
            <span class="select-none material-symbols-outlined text-sm">bolt</span>Bulk Power
          </button>
        </div>
        <button @click="openModal('sync-confirm')"
          class="flex items-center gap-1.5 px-4 py-2.5 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 rounded-xl font-bold text-sm transition-all">
          <span class="select-none material-symbols-outlined text-sm" :class="isSyncing ? 'animate-spin' : ''">sync</span>
          Sync Proxmox
        </button>
        <button @click="openModal('add-asset')"
          class="flex items-center gap-1.5 px-4 py-2.5 bg-primary hover:bg-blue-700 text-white rounded-xl font-bold text-sm shadow-lg shadow-primary/25 hover:-translate-y-0.5 active:translate-y-0 transition-all">
          <span class="select-none material-symbols-outlined text-sm">add</span>
          Add Asset
        </button>
      </div>
    </div>

    <!-- ── Stats ─────────────────────────────── -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-7">
      <div class="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Total Aset</p>
        <p class="text-3xl font-black text-slate-900 dark:text-white">{{ String(stats.total).padStart(2,'0') }}</p>
        <div class="flex gap-2 mt-2">
          <span class="text-[10px] font-bold text-slate-400">VM:{{ stats.vms }}</span>
          <span class="text-[10px] font-bold text-slate-400">LXC:{{ stats.lxc }}</span>
          <span class="text-[10px] font-bold text-slate-400">Fisik:{{ stats.physical }}</span>
        </div>
      </div>
      <div class="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Online</p>
        <p class="text-3xl font-black text-emerald-600 dark:text-emerald-400">{{ String(stats.online).padStart(2,'0') }}</p>
        <div class="flex items-center gap-1.5 mt-2">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse"></span>
          <span class="text-[10px] font-bold text-emerald-600 dark:text-emerald-400">Running</span>
        </div>
      </div>
      <div class="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Offline</p>
        <p class="text-3xl font-black" :class="stats.offline > 0 ? 'text-slate-600 dark:text-slate-400' : 'text-slate-300 dark:text-slate-700'">
          {{ String(stats.offline).padStart(2,'0') }}
        </p>
        <div v-if="stats.provisioning > 0" class="flex items-center gap-1.5 mt-2">
          <span class="w-1.5 h-1.5 rounded-full bg-amber-500 animate-pulse"></span>
          <span class="text-[10px] font-bold text-amber-600">{{ stats.provisioning }} booting</span>
        </div>
      </div>
      <div class="relative bg-primary dark:bg-blue-900 p-5 rounded-2xl shadow-lg shadow-primary/20 text-white overflow-hidden group">
        <div class="relative z-10">
          <p class="text-[10px] font-black text-blue-200 uppercase tracking-widest mb-2">Proxmox Nodes</p>
          <p class="text-3xl font-black">{{ String(proxmoxNodes.length).padStart(2,'0') }}</p>
          <p class="text-[10px] text-blue-200 mt-2 font-bold">
            {{ proxmoxNodes.filter(n => n.status === 'online').length }} aktif
          </p>
        </div>
        <span class="select-none material-symbols-outlined absolute -right-3 -bottom-3 text-[80px] opacity-10 group-hover:rotate-12 transition-transform duration-700">storage</span>
      </div>
    </div>

    <!-- ── Tabs ──────────────────────────────── -->
    <div class="flex gap-1 mb-5 p-1 bg-slate-100 dark:bg-slate-800/60 rounded-xl w-fit">
      <button v-for="tab in (['assets', 'nodes', 'schedules'] as const)" :key="tab"
        @click="activeTab = tab"
        :class="['px-5 py-2 rounded-lg text-sm font-bold capitalize transition-all',
          activeTab === tab ? 'bg-white dark:bg-slate-900 text-primary shadow-sm' : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200']">
        {{ tab === 'nodes' ? 'Proxmox Nodes' : tab.charAt(0).toUpperCase() + tab.slice(1) }}
        <span v-if="tab === 'assets'" class="ml-1.5 text-[10px] bg-primary/10 text-primary px-1.5 py-0.5 rounded-full">{{ assets.length }}</span>
        <span v-if="tab === 'nodes'" class="ml-1.5 text-[10px] bg-slate-200 dark:bg-slate-700 text-slate-600 dark:text-slate-400 px-1.5 py-0.5 rounded-full">{{ proxmoxNodes.length }}</span>
        <span v-if="tab === 'schedules'" class="ml-1.5 text-[10px] bg-amber-100 dark:bg-amber-900/30 text-amber-600 px-1.5 py-0.5 rounded-full">{{ schedules.length }}</span>
      </button>
    </div>

    <!-- ════════════════════════════════════════ -->
    <!-- TAB: ASSETS                              -->
    <!-- ════════════════════════════════════════ -->
    <div v-if="activeTab === 'assets'">

      <!-- Filter Bar -->
      <div class="flex flex-wrap gap-3 mb-4">
        <div class="relative flex-1 min-w-[200px]">
          <span class="select-none material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-slate-400 text-lg">search</span>
          <input v-model="searchQuery" type="text" placeholder="Cari hostname atau node..."
            class="w-full pl-9 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all" />
        </div>
        <select v-model="filterType"
          class="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm text-slate-700 dark:text-slate-300 focus:outline-none focus:ring-2 focus:ring-primary/50 transition-all">
          <option value="all">Semua Tipe</option>
          <option value="virtual_machine">Virtual Machine</option>
          <option value="lxc">LXC Container</option>
          <option value="physical_node">Physical Node</option>
        </select>
        <select v-model="filterStatus"
          class="px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-sm text-slate-700 dark:text-slate-300 focus:outline-none focus:ring-2 focus:ring-primary/50 transition-all">
          <option value="all">Semua Status</option>
          <option value="online">Online</option>
          <option value="offline">Offline</option>
          <option value="provisioning">Provisioning</option>
          <option value="error">Error</option>
        </select>
      </div>

      <!-- Skeleton -->
      <div v-if="isLoading" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
        <div v-for="i in 4" :key="i" class="flex items-center gap-4 px-6 py-5 border-b border-slate-100 dark:border-slate-800 last:border-0">
          <div class="w-4 h-4 rounded bg-slate-200 dark:bg-slate-700 animate-pulse"></div>
          <div class="w-10 h-10 rounded-xl bg-slate-200 dark:bg-slate-700 animate-pulse flex-shrink-0"></div>
          <div class="flex-1 space-y-2">
            <div class="h-3.5 bg-slate-200 dark:bg-slate-700 rounded-full w-36 animate-pulse"></div>
            <div class="h-2.5 bg-slate-100 dark:bg-slate-800 rounded-full w-52 animate-pulse"></div>
          </div>
          <div class="h-6 w-16 bg-slate-100 dark:bg-slate-800 rounded-full animate-pulse"></div>
        </div>
      </div>

      <!-- Empty -->
      <div v-else-if="filteredAssets.length === 0"
        class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 py-20 flex flex-col items-center gap-4">
        <div class="w-16 h-16 rounded-2xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
          <span class="select-none material-symbols-outlined text-3xl text-slate-400">dns</span>
        </div>
        <div class="text-center">
          <p class="font-bold text-slate-700 dark:text-slate-300 mb-1">Belum ada aset</p>
          <p class="text-sm text-slate-400">Sync dari Proxmox atau tambahkan manual.</p>
        </div>
        <div class="flex gap-2">
          <button @click="openModal('sync-confirm')"
            class="flex items-center gap-2 px-5 py-2.5 bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300 rounded-xl font-bold text-sm hover:-translate-y-0.5 transition-all">
            <span class="select-none material-symbols-outlined text-sm">sync</span>Sync Proxmox
          </button>
          <button @click="openModal('add-asset')"
            class="flex items-center gap-2 px-5 py-2.5 bg-primary text-white rounded-xl font-bold text-sm hover:-translate-y-0.5 transition-all shadow-lg shadow-primary/25">
            <span class="select-none material-symbols-outlined text-sm">add</span>Add Manual
          </button>
        </div>
      </div>

      <!-- Table -->
      <div v-else class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <table class="w-full text-left">
          <thead>
            <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
              <th class="px-4 py-4 w-10">
                <input type="checkbox" :checked="allSelected" @change="toggleSelectAll" class="..." />
              </th>

              <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('hostname')">
                <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
                  Aset
                  <span class="select-none material-symbols-outlined text-[14px]">
                    {{ sortKey === 'hostname' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>

              <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('tags')">
                <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
                  Tags
                  <span class="select-none material-symbols-outlined text-[14px]">
                    {{ sortKey === 'tags' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>

              <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('network')">
                <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
                  Network
                  <span class="select-none material-symbols-outlined text-[14px]">
                    {{ sortKey === 'network' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>

              <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('cpu_cores')">
                <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
                  Spesifikasi
                  <span class="select-none material-symbols-outlined text-[14px]">
                    {{ sortKey === 'cpu_cores' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>

              <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('status')">
                <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
                  Status
                  <span class="select-none material-symbols-outlined text-[14px]">
                    {{ sortKey === 'status' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>

              <th class="px-4 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest text-right">Power & Aksi</th>
            </tr>
          </thead>



          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="asset in filteredAssets" :key="asset.id" 
              class="group hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors">
              
              <td class="px-4 py-5">
                <input type="checkbox" :checked="selectedAssets.has(asset.id)" @change="toggleSelect(asset.id)" class="w-4 h-4 rounded accent-primary cursor-pointer" />
              </td>

              <td class="px-4 py-5">
                <div class="flex items-center gap-3">
                  <div :class="['w-10 h-10 rounded-xl flex-shrink-0 flex items-center justify-center', 
                    asset.status === 'online' ? 'bg-emerald-100 dark:bg-emerald-900/30' : 'bg-slate-100 dark:bg-slate-800']">
                    <span :class="['material-symbols-outlined text-lg', 
                      asset.status === 'online' ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-500']">
                      {{ assetTypeIcon[asset.asset_type] || 'computer' }}
                    </span>
                  </div>
                  <div>
                    <p class="text-sm font-bold text-slate-900 dark:text-white leading-none mb-1.5">{{ asset.hostname }}</p>
                    <div class="flex items-center gap-2 flex-wrap">
                      <span class="text-[10px] font-black text-slate-400 bg-slate-100 dark:bg-slate-800 px-1.5 py-0.5 rounded uppercase">
                        {{ assetTypeLabel[asset.asset_type] }}
                      </span>
                      <span v-if="asset.proxmox_node" class="text-[10px] text-slate-400 font-mono">
                        {{ asset.proxmox_node }}{{ asset.vmid ? `#${asset.vmid}` : '' }}
                      </span>
                    </div>
                  </div>
                </div>
              </td>

              <td class="px-4 py-5">
                <div class="flex flex-wrap gap-1 max-w-[140px]">
                  <span v-for="tag in parseTags(asset.tags)" :key="tag" 
                    class="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-md text-[10px] font-bold bg-slate-100 dark:bg-slate-800 text-slate-500 border border-slate-200 dark:border-slate-700">
                    {{ tag }}
                  </span>
                  <button @click.stop="openTagsEditor(asset)" class="text-[10px] text-slate-400 hover:text-primary border border-dashed px-1.5 rounded opacity-0 group-hover:opacity-100 transition-opacity">
                    + tag
                  </button>
                </div>
              </td>

              <td class="px-4 py-5">
                <div class="space-y-1">
                  <div v-if="asset.network_interface?.ip_kampus" class="flex items-center gap-2">
                    <span class="w-1.5 h-1.5 rounded-full bg-blue-400"></span>
                    <code class="text-[10px] font-mono text-slate-600 dark:text-slate-400">{{ asset.network_interface.ip_kampus }}</code>
                    <span class="text-[9px] text-blue-500 font-bold uppercase tracking-tighter">Kampus</span>
                  </div>
                  <div v-if="asset.network_interface?.ip_privat" class="flex items-center gap-2">
                    <span class="w-1.5 h-1.5 rounded-full bg-slate-400"></span>
                    <code class="text-[10px] font-mono text-slate-600 dark:text-slate-400">{{ asset.network_interface.ip_privat }}</code>
                    <span class="text-[9px] text-slate-400 font-bold uppercase tracking-tighter">Privat</span>
                  </div>
                  <div v-if="asset.network_interface?.ip_tailscale" class="flex items-center gap-2">
                    <span class="w-1.5 h-1.5 rounded-full bg-violet-400"></span>
                    <code class="text-[10px] font-mono text-slate-600 dark:text-slate-400">{{ asset.network_interface.ip_tailscale }}</code>
                    <span class="text-[9px] text-violet-500 font-bold uppercase tracking-tighter">Tailscale</span>
                  </div>
                </div>
              </td>

              <td class="px-4 py-5">
                <div class="space-y-0.5 text-[11px] text-slate-500 dark:text-slate-400 font-mono">
                  <div class="flex items-center gap-1">
                    <span class="select-none material-symbols-outlined text-[12px]">memory</span> {{ asset.cpu_cores }} vCPU
                  </div>
                  <div class="flex items-center gap-1">
                    <span class="select-none material-symbols-outlined text-[12px]">developer_board</span> {{ formatBytes(asset.ram_mb! * 1024 * 1024) }}
                  </div>
                </div>
              </td>

              <td class="px-4 py-5">
                <div :class="['inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-black uppercase', statusConfig[asset.status]?.badge]">
                  <span :class="['w-1.5 h-1.5 rounded-full', statusConfig[asset.status]?.dot]"></span>
                  {{ statusConfig[asset.status]?.label }}
                </div>
              </td>

              <td class="px-4 py-5">
                <div class="flex justify-end items-center gap-0.5">
                  <button v-if="asset.status === 'offline'"
                    @click="confirmPower(asset, asset.asset_type === 'physical_node' ? 'wake_up' : 'start')"
                    class="p-2 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-900/20 transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[18px]">power_settings_new</span>
                  </button>

                  <template v-if="asset.status === 'online'">
                    <button v-if="asset.asset_type !== 'physical_node'" @click="confirmPower(asset, 'reboot')"
                      class="p-2 rounded-lg text-slate-400 hover:text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-900/20 transition-all opacity-0 group-hover:opacity-100">
                      <span class="select-none material-symbols-outlined text-[18px]">restart_alt</span>
                    </button>
                    <button @click="confirmPower(asset, asset.asset_type === 'physical_node' ? 'shutdown' : 'stop')"
                      class="p-2 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all opacity-0 group-hover:opacity-100">
                      <span class="select-none material-symbols-outlined text-[18px]">stop_circle</span>
                    </button>
                  </template>

                  <button @click="openEditNetwork(asset)" class="p-2 rounded-lg text-slate-400 hover:text-primary hover:bg-primary/10 transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[18px]">lan</span>
                  </button>
                  <button @click="deleteAsset(asset)" class="p-2 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[18px]">delete</span>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- ════════════════════════════════════════ -->
    <!-- TAB: PROXMOX NODES                       -->
    <!-- ════════════════════════════════════════ -->
    <div v-else-if="activeTab === 'nodes'">
      <div v-if="proxmoxNodes.length === 0"
        class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 py-20 flex flex-col items-center gap-4">
        <div class="w-16 h-16 rounded-2xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
          <span class="select-none material-symbols-outlined text-3xl text-slate-400">storage</span>
        </div>
        <p class="font-bold text-slate-700 dark:text-slate-300">Proxmox tidak dapat dijangkau</p>
        <p class="text-sm text-slate-400">Pastikan PROXMOX_HOST dan PROXMOX_API_TOKEN sudah dikonfigurasi di .env</p>
      </div>

      <div v-else class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        <div v-for="node in proxmoxNodes" :key="node.node"
          class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 p-6 shadow-sm hover:shadow-md transition-shadow">
          <div class="flex items-start justify-between mb-4">
            <div class="flex items-center gap-3">
              <div :class="['w-10 h-10 rounded-xl flex items-center justify-center',
                node.status === 'online' ? 'bg-emerald-100 dark:bg-emerald-900/30' : 'bg-slate-100 dark:bg-slate-800']">
                <span :class="['material-symbols-outlined text-lg',
                  node.status === 'online' ? 'text-emerald-600 dark:text-emerald-400' : 'text-slate-400']">
                  storage
                </span>
              </div>
              <div>
                <p class="font-black text-slate-900 dark:text-white text-sm">{{ node.node }}</p>
                <p class="text-[10px] text-slate-400 font-medium">Proxmox VE Node</p>
              </div>
            </div>
            <span :class="['inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-black uppercase',
              node.status === 'online' ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400' : 'bg-slate-100 text-slate-500']">
              <span :class="['w-1.5 h-1.5 rounded-full', node.status === 'online' ? 'bg-emerald-500 animate-pulse' : 'bg-slate-400']"></span>
              {{ node.status }}
            </span>
          </div>

          <!-- CPU Usage -->
          <div class="mb-3">
            <div class="flex justify-between text-[10px] font-bold text-slate-500 mb-1">
              <span>CPU</span>
              <span>{{ node.maxcpu }} cores · {{ ((node.cpu ?? 0) * 100).toFixed(1) }}%</span>
            </div>
            <div class="h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
              <div class="h-full bg-primary rounded-full transition-all"
                :style="{ width: `${(node.cpu ?? 0) * 100}%` }"></div>
            </div>
          </div>

          <!-- RAM Usage -->
          <div class="mb-4">
            <div class="flex justify-between text-[10px] font-bold text-slate-500 mb-1">
              <span>RAM</span>
              <span>{{ formatBytes(node.mem) }} / {{ formatBytes(node.maxmem) }}</span>
            </div>
            <div class="h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
              <div class="h-full bg-violet-500 rounded-full transition-all"
                :style="{ width: `${node.maxmem ? (node.mem ?? 0) / node.maxmem * 100 : 0}%` }"></div>
            </div>
          </div>

          <div class="flex justify-between text-[11px] text-slate-400 font-medium">
            <span>Uptime: {{ formatUptime(node.uptime) }}</span>
            <button @click="fetchProxmoxNodes()"
              class="flex items-center gap-1 text-primary hover:underline font-bold">
              <span class="select-none material-symbols-outlined text-[12px]">refresh</span>Refresh
            </button>
          </div>
        </div>
      </div>
    </div>

    <!-- ════════════════════════════════════════ -->
    <!-- TAB: SCHEDULES                           -->
    <!-- ════════════════════════════════════════ -->
    <div v-else-if="activeTab === 'schedules'">
      <div class="flex justify-end mb-4">
        <button @click="() => { formSchedule.asset_ids = Array.from(selectedAssets); openModal('add-schedule') }"
          class="flex items-center gap-1.5 px-4 py-2.5 bg-primary hover:bg-blue-700 text-white rounded-xl font-bold text-sm shadow-lg shadow-primary/25 hover:-translate-y-0.5 transition-all">
          <span class="select-none material-symbols-outlined text-sm">schedule</span>
          Buat Jadwal
        </button>
      </div>

      <div v-if="schedules.length === 0"
        class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 py-20 flex flex-col items-center gap-4">
        <div class="w-16 h-16 rounded-2xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
          <span class="select-none material-symbols-outlined text-3xl text-slate-400">schedule</span>
        </div>
        <div class="text-center">
          <p class="font-bold text-slate-700 dark:text-slate-300 mb-1">Belum ada jadwal power</p>
          <p class="text-sm text-slate-400">Otomatisasi nyala/mati lab dengan cron expression.</p>
        </div>
      </div>

      <!-- <div v-else class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <table class="w-full text-left">
          <thead>
            <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Jadwal</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Aksi</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Cron</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Aset</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Eksekusi Berikutnya</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest text-right">Aksi</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="sched in schedules" :key="sched.id"
              class="group hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors">
              <td class="px-6 py-5">
                <div class="flex items-center gap-2">
                  <span :class="['w-2 h-2 rounded-full flex-shrink-0', sched.is_active ? 'bg-emerald-500 animate-pulse' : 'bg-slate-300']"></span>
                  <p class="text-sm font-bold text-slate-900 dark:text-white">{{ sched.name }}</p>
                </div>
              </td>
              <td class="px-6 py-5">
                <span :class="['inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-[10px] font-black uppercase',
                  sched.action === 'wake_up' ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400'
                  : 'bg-red-100 text-red-800 dark:bg-red-900/30 dark:text-red-400']">
                  <span class="select-none material-symbols-outlined text-[10px]">{{ sched.action === 'wake_up' ? 'power_settings_new' : 'stop_circle' }}</span>
                  {{ sched.action === 'wake_up' ? 'Wake Up' : 'Shutdown' }}
                </span>
              </td>
              <td class="px-6 py-5">
                <code class="px-2.5 py-1 rounded-lg text-[10px] font-mono bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-700">
                  {{ sched.cron_expression }}
                </code>
              </td>
              <td class="px-6 py-5">
                <span class="text-xs font-bold text-slate-600 dark:text-slate-400">{{ sched.asset_ids.length }} aset</span>
              </td>
              <td class="px-6 py-5 text-xs text-slate-500 font-medium">{{ sched.next_run ?? '—' }}</td>
              <td class="px-6 py-5 text-right">
                <button @click="deleteSchedule(sched.id, sched.name)"
                  class="p-2 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all opacity-0 group-hover:opacity-100">
                  <span class="select-none material-symbols-outlined text-[18px]">delete</span>
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div> -->
      <div v-else class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <table class="w-full text-left">
          <!-- <thead>
            <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
              <th class="px-4 py-4 w-10">
                <input type="checkbox" :checked="allSelected" @change="toggleSelectAll"
                  class="w-4 h-4 rounded accent-primary cursor-pointer" />
              </th>


              <th class="px-4 py-4 cursor-pointer select-none" @click="setSort('hostname')">
                <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest hover:text-primary transition-colors">
                  Aset
                  <span class="select-none material-symbols-outlined text-[12px]">
                    {{ sortKey === 'hostname' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>

              <th class="px-4 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Network</th>

              <th class="px-4 py-4 cursor-pointer select-none" @click="setSort('cpu_cores')">
                <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest hover:text-primary transition-colors">
                  Spesifikasi
                  <span class="select-none material-symbols-outlined text-[12px]">
                    {{ sortKey === 'cpu_cores' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>

              <th class="px-4 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Tags</th>

              <th class="px-4 py-4 cursor-pointer select-none" @click="setSort('status')">
                <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest hover:text-primary transition-colors">
                  Status
                  <span class="select-none material-symbols-outlined text-[12px]">
                    {{ sortKey === 'status' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
                  </span>
                </div>
              </th>

              <th class="px-4 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest text-right">Power & Aksi</th>
            </tr>
          </thead> -->
          <thead>
  <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
    <th class="px-4 py-4 w-10">
      <input type="checkbox" :checked="allSelected" @change="toggleSelectAll" class="..." />
    </th>

    <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('hostname')">
      <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
        Aset
        <span class="select-none material-symbols-outlined text-[12px]">
          {{ sortKey === 'hostname' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
        </span>
      </div>
    </th>

    <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('network')">
      <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
        Network
        <span class="select-none material-symbols-outlined text-[12px]">
          {{ sortKey === 'network' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
        </span>
      </div>
    </th>

    <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('cpu_cores')">
      <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
        Spesifikasi
        <span class="select-none material-symbols-outlined text-[12px]">
          {{ sortKey === 'cpu_cores' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
        </span>
      </div>
    </th>

    <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('tags')">
      <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
        Tags
        <span class="select-none material-symbols-outlined text-[12px]">
          {{ sortKey === 'tags' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
        </span>
      </div>
    </th>

    <th class="px-4 py-4 cursor-pointer select-none group/h" @click="setSort('status')">
      <div class="flex items-center gap-1 text-[10px] font-black text-slate-400 uppercase tracking-widest group-hover/h:text-primary transition-colors">
        Status
        <span class="select-none material-symbols-outlined text-[12px]">
          {{ sortKey === 'status' ? (sortDir === 'asc' ? 'arrow_upward' : 'arrow_downward') : 'unfold_more' }}
        </span>
      </div>
    </th>

    <th class="px-4 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest text-right">Power & Aksi</th>
  </tr>
</thead>

          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="asset in filteredAssets" :key="asset.id"
              class="group hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors"
              :class="selectedAssets.has(asset.id) ? 'bg-primary/5 dark:bg-primary/10' : ''">

              <!-- Checkbox -->
              <td class="px-4 py-4">
                <input type="checkbox" :checked="selectedAssets.has(asset.id)"
                  @change="toggleSelect(asset.id)"
                  class="w-4 h-4 rounded accent-primary cursor-pointer" />
              </td>

              <!-- Aset Info -->
              <td class="px-4 py-4">
                <div class="flex items-center gap-3">
                  <div :class="['w-9 h-9 rounded-xl flex-shrink-0 flex items-center justify-center',
                    asset.status === 'online' ? 'bg-emerald-100 dark:bg-emerald-900/30'
                    : asset.status === 'provisioning' ? 'bg-amber-100 dark:bg-amber-900/30'
                    : asset.status === 'error' ? 'bg-red-100 dark:bg-red-900/30'
                    : 'bg-slate-100 dark:bg-slate-800']">
                    <span :class="['material-symbols-outlined text-base',
                      asset.status === 'online' ? 'text-emerald-600 dark:text-emerald-400'
                      : asset.status === 'provisioning' ? 'text-amber-600 dark:text-amber-400'
                      : asset.status === 'error' ? 'text-red-600 dark:text-red-400'
                      : 'text-slate-400']">
                      {{ assetTypeIcon[asset.asset_type] }}
                    </span>
                  </div>
                  <div>
                    <p class="text-sm font-bold text-slate-900 dark:text-white leading-none mb-0.5">{{ asset.hostname }}</p>
                    <div class="flex items-center gap-1.5 flex-wrap">
                      <span class="text-[10px] font-black text-slate-400 bg-slate-100 dark:bg-slate-800 px-1.5 py-0.5 rounded uppercase">
                        {{ assetTypeLabel[asset.asset_type] }}
                      </span>
                      <span v-if="asset.proxmox_node" class="text-[10px] text-slate-400 font-mono">
                        {{ asset.proxmox_node }}{{ asset.vmid ? `#${asset.vmid}` : '' }}
                      </span>
                      <span v-if="asset.location" class="text-[10px] text-slate-400 italic truncate max-w-[120px]">
                        📍 {{ asset.location }}
                      </span>
                    </div>
                  </div>
                </div>
              </td>

              <!-- Network Multi-IP -->
              <td class="px-4 py-4">
                <div class="space-y-0.5">
                  <div v-if="asset.network_interface?.ip_kampus" class="flex items-center gap-1.5">
                    <span class="w-1.5 h-1.5 rounded-full bg-blue-400 flex-shrink-0"></span>
                    <code class="text-[10px] font-mono text-slate-600 dark:text-slate-400">{{ asset.network_interface.ip_kampus }}</code>
                    <span class="text-[9px] text-blue-500 font-bold">K</span>
                  </div>
                  <div v-if="asset.network_interface?.ip_privat" class="flex items-center gap-1.5">
                    <span class="w-1.5 h-1.5 rounded-full bg-slate-400 flex-shrink-0"></span>
                    <code class="text-[10px] font-mono text-slate-600 dark:text-slate-400">{{ asset.network_interface.ip_privat }}</code>
                    <span class="text-[9px] text-slate-400 font-bold">P</span>
                  </div>
                  <div v-if="asset.network_interface?.ip_tailscale" class="flex items-center gap-1.5">
                    <span class="w-1.5 h-1.5 rounded-full bg-violet-400 flex-shrink-0"></span>
                    <code class="text-[10px] font-mono text-slate-600 dark:text-slate-400">{{ asset.network_interface.ip_tailscale }}</code>
                    <span class="text-[9px] text-violet-500 font-bold">T</span>
                  </div>
                  <button v-if="!asset.network_interface?.ip_kampus && !asset.network_interface?.ip_privat && !asset.network_interface?.ip_tailscale"
                    @click="openEditNetwork(asset)"
                    class="text-[10px] text-primary hover:underline font-bold">+ Set IP</button>
                </div>
              </td>

              <!-- Spesifikasi -->
              <td class="px-4 py-4">
                <div class="space-y-0.5 text-[11px] text-slate-500 dark:text-slate-400 font-mono">
                  <div v-if="asset.cpu_cores" class="flex items-center gap-1">
                    <span class="select-none material-symbols-outlined text-[11px]">memory</span>{{ asset.cpu_cores }}c
                  </div>
                  <div v-if="asset.ram_mb" class="flex items-center gap-1">
                    <span class="select-none material-symbols-outlined text-[11px]">developer_board</span>{{ formatBytes(asset.ram_mb * 1024 * 1024) }}
                  </div>
                  <div v-if="asset.disk_gb" class="flex items-center gap-1">
                    <span class="select-none material-symbols-outlined text-[11px]">hard_drive</span>{{ asset.disk_gb }}GB
                  </div>
                </div>
              </td>

              <!-- Tags -->
              <td class="px-4 py-4">
                <div class="flex flex-wrap gap-1 max-w-[160px]">
                  <!-- Tag pills -->
                  <span v-for="tag in parseTags(asset.tags)" :key="tag"
                    class="group/tag inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md text-[10px] font-bold bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-700 hover:border-red-300 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all cursor-default">
                    {{ tag }}
                    <button @click.stop="removeTag(asset, tag)"
                      class="opacity-0 group-hover/tag:opacity-100 transition-opacity text-red-400 hover:text-red-600 leading-none ml-0.5">
                      <span class="select-none material-symbols-outlined text-[10px]">close</span>
                    </button>
                  </span>

                  <!-- Inline add tag -->
                  <div v-if="editingTagsAsset?.id === asset.id" class="flex items-center gap-1">
                    <input v-model="tagInput" type="text"
                      placeholder="tag..."
                      @keydown="handleTagInputKeydown($event, asset)"
                      @blur="() => { if (!tagInput.trim()) closeTagsEditor() }"
                      class="w-16 px-1.5 py-0.5 rounded-md text-[10px] border border-primary/50 bg-white dark:bg-slate-800 text-slate-900 dark:text-white focus:outline-none focus:ring-1 focus:ring-primary"
                      ref="tagInputRef"
                      autofocus />
                    <button @click="() => { addTag(asset, tagInput); tagInput = '' }"
                      class="text-primary hover:text-blue-700 transition-colors">
                      <span class="select-none material-symbols-outlined text-[14px]">check</span>
                    </button>
                    <button @click="closeTagsEditor"
                      class="text-slate-400 hover:text-red-500 transition-colors">
                      <span class="select-none material-symbols-outlined text-[14px]">close</span>
                    </button>
                  </div>

                  <!-- Add button -->
                  <button v-else @click.stop="openTagsEditor(asset)"
                    class="inline-flex items-center gap-0.5 px-1.5 py-0.5 rounded-md text-[10px] font-bold text-slate-400 hover:text-primary hover:bg-primary/10 border border-dashed border-slate-300 dark:border-slate-600 hover:border-primary transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[10px]">add</span>tag
                  </button>
                </div>
              </td>

              <!-- Status -->
              <td class="px-4 py-4">
                <div :class="['inline-flex items-center gap-1.5 px-2 py-1 rounded-full text-[10px] font-black uppercase', statusConfig[asset.status]?.badge]">
                  <span :class="['w-1.5 h-1.5 rounded-full flex-shrink-0', statusConfig[asset.status]?.dot]"></span>
                  {{ statusConfig[asset.status]?.label }}
                </div>
              </td>

              <!-- Actions — Power -->
              <td class="px-4 py-4">
                <div class="flex justify-end items-center gap-0.5">

                  <!-- OFFLINE: Wake Up / Start -->
                  <template v-if="asset.status === 'offline'">
                    <button
                      @click="confirmPower(asset, asset.asset_type === 'physical_node' ? 'wake_up' : 'start')"
                      :title="asset.asset_type === 'physical_node' ? 'Wake-on-LAN' : 'Start VM'"
                      class="p-1.5 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-900/20 transition-all opacity-0 group-hover:opacity-100"
                    >
                      <span class="select-none material-symbols-outlined text-[16px]">power_settings_new</span>
                    </button>
                  </template>

                  <!-- ONLINE: Power actions -->
                  <template v-if="asset.status === 'online'">

                    <!-- Reboot (VM/LXC only) -->
                    <button v-if="asset.asset_type !== 'physical_node'"
                      @click="confirmPower(asset, 'reboot')"
                      title="Reboot — Restart OS normal"
                      class="p-1.5 rounded-lg text-slate-400 hover:text-amber-600 hover:bg-amber-50 dark:hover:bg-amber-900/20 transition-all opacity-0 group-hover:opacity-100">
                      <span class="select-none material-symbols-outlined text-[16px]">restart_alt</span>
                    </button>

                    <!-- Reset (force reboot, VM only) -->
                    <button v-if="asset.asset_type === 'virtual_machine'"
                      @click="confirmPower(asset, 'reset')"
                      title="Reset — Force reboot (hard reset, tanpa graceful)"
                      class="p-1.5 rounded-lg text-slate-400 hover:text-orange-600 hover:bg-orange-50 dark:hover:bg-orange-900/20 transition-all opacity-0 group-hover:opacity-100">
                      <span class="select-none material-symbols-outlined text-[16px]">device_reset</span>
                    </button>

                    <!-- Suspend/Pause (VM only) -->
                    <button v-if="asset.asset_type === 'virtual_machine'"
                      @click="confirmPower(asset, 'suspend')"
                      title="Suspend — Pause VM ke RAM (tidak hemat daya)"
                      class="p-1.5 rounded-lg text-slate-400 hover:text-sky-600 hover:bg-sky-50 dark:hover:bg-sky-900/20 transition-all opacity-0 group-hover:opacity-100">
                      <span class="select-none material-symbols-outlined text-[16px]">pause_circle</span>
                    </button>

                    <!-- Shutdown: Graceful (Physical) / Stop: Force (VM/LXC) -->
                    <button
                      @click="confirmPower(asset, asset.asset_type === 'physical_node' ? 'shutdown' : 'stop')"
                      :title="asset.asset_type === 'physical_node'
                        ? 'Shutdown — Graceful via SSH (aman, tunggu proses selesai)'
                        : 'Stop — Force stop VM (tidak graceful, data mungkin hilang)'"
                      class="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all opacity-0 group-hover:opacity-100">
                      <span class="select-none material-symbols-outlined text-[16px]">stop_circle</span>
                    </button>

                  </template>

                  <!-- PROVISIONING -->
                  <template v-if="asset.status === 'provisioning'">
                    <div class="p-1.5 opacity-50" title="Sedang booting...">
                      <span class="select-none material-symbols-outlined text-[16px] text-amber-500 animate-spin">autorenew</span>
                    </div>
                  </template>

                  <!-- Edit Network (selalu tampil) -->
                  <button @click="openEditNetwork(asset)" title="Edit Network IP"
                    class="p-1.5 rounded-lg text-slate-400 hover:text-primary hover:bg-primary/10 transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[16px]">lan</span>
                  </button>

                  <!-- Delete -->
                  <button @click="deleteAsset(asset)" title="Hapus dari inventaris"
                    class="p-1.5 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[16px]">delete</span>
                  </button>

                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>


    <!-- ════════════════════════════════════════ -->
    <!-- MODALS                                   -->
    <!-- ════════════════════════════════════════ -->

    <Transition name="fade">
      <div v-if="activeModal" @click="closeModal"
        class="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm"></div>
    </Transition>

    <!-- ── Modal: Add Asset ──────────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'add-asset'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-2xl bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden max-h-[90vh] flex flex-col">
          <div class="flex items-center justify-between px-6 py-5 border-b border-slate-100 dark:border-slate-800">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-xl bg-primary/10 flex items-center justify-center">
                <span class="select-none material-symbols-outlined text-primary text-lg">add_circle</span>
              </div>
              <div>
                <h3 class="font-black text-slate-900 dark:text-white text-sm">Tambah Aset Manual</h3>
                <p class="text-[10px] text-slate-400">VM, LXC Container, atau Physical Node</p>
              </div>
            </div>
            <button @click="closeModal" class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 transition-colors">
              <span class="select-none material-symbols-outlined text-lg">close</span>
            </button>
          </div>

          <div class="px-6 py-5 space-y-4 overflow-y-auto">
            <div v-if="errorMsg" class="flex items-start gap-2.5 p-3.5 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl">
              <span class="select-none material-symbols-outlined text-red-500 text-sm mt-0.5">error</span>
              <p class="text-xs text-red-700 dark:text-red-400 font-medium">{{ errorMsg }}</p>
            </div>

            <!-- Tipe Aset -->
            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-2">Tipe Aset <span class="text-red-500">*</span></label>
              <div class="grid grid-cols-3 gap-2">
                <button v-for="type in ['virtual_machine', 'lxc', 'physical_node']" :key="type"
                  @click="formAsset.asset_type = type"
                  :class="['flex flex-col items-center gap-1 p-3 rounded-xl border-2 transition-all text-xs font-bold',
                    formAsset.asset_type === type
                      ? 'border-primary bg-primary/5 dark:bg-primary/10 text-primary'
                      : 'border-slate-200 dark:border-slate-700 text-slate-500 hover:border-slate-300']">
                  <span class="select-none material-symbols-outlined text-xl">{{ assetTypeIcon[type] }}</span>
                  {{ assetTypeLabel[type] }}
                </button>
              </div>
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div class="col-span-2">
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Hostname <span class="text-red-500">*</span></label>
                <input v-model="formAsset.hostname" type="text" placeholder="vm-webserver-01"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Proxmox Node</label>
                <input v-model="formAsset.proxmox_node" type="text" placeholder="pve-node-1"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">VMID</label>
                <input v-model.number="formAsset.vmid" type="number" placeholder="200"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              </div>
            </div>

            <!-- Resource (hanya VM/LXC) -->
            <div v-if="formAsset.asset_type !== 'physical_node'" class="grid grid-cols-3 gap-3">
              <div>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">CPU Cores</label>
                <input v-model.number="formAsset.cpu_cores" type="number" min="1" max="128"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all" />
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">RAM (MB)</label>
                <input v-model.number="formAsset.ram_mb" type="number" min="256"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all" />
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Disk (GB)</label>
                <input v-model.number="formAsset.disk_gb" type="number" min="1"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all" />
              </div>
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">MAC Address (WOL)</label>
                <input v-model="formAsset.mac_address" type="text" placeholder="AA:BB:CC:DD:EE:FF"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              </div>
              <div v-if="formAsset.asset_type !== 'physical_node'">
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">OS Template</label>
                <select v-model="formAsset.os_template"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all">
                  <option>ubuntu-24.04</option>
                  <option>ubuntu-22.04</option>
                  <option>debian-12</option>
                  <option>debian-11</option>
                  <option>alpine-3.19</option>
                </select>
              </div>
              <div v-else>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Lokasi Fisik</label>
                <input v-model="formAsset.location" type="text" placeholder="Lab Lantai 3, Ruang 301"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              </div>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Deskripsi</label>
              <textarea v-model="formAsset.description" rows="2" placeholder="Deskripsi singkat aset..."
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400 resize-none"></textarea>
            </div>
          </div>

          <div class="flex gap-3 px-6 py-4 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-100 dark:border-slate-800">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">Batal</button>
            <button @click="createAsset" :disabled="isSubmitting || !formAsset.hostname"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-primary hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-bold transition-all">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>add</span>
              {{ isSubmitting ? 'Menyimpan...' : 'Tambah Aset' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- ── Modal: Edit Network ───────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'edit-network'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-md bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div class="flex items-center justify-between px-6 py-5 border-b border-slate-100 dark:border-slate-800">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-xl bg-violet-100 dark:bg-violet-900/30 flex items-center justify-center">
                <span class="select-none material-symbols-outlined text-violet-600 dark:text-violet-400 text-lg">lan</span>
              </div>
              <div>
                <h3 class="font-black text-slate-900 dark:text-white text-sm">Edit Network Interface</h3>
                <p class="text-[10px] text-slate-400 font-mono">{{ formNetwork.hostname }}</p>
              </div>
            </div>
            <button @click="closeModal" class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 transition-colors">
              <span class="select-none material-symbols-outlined text-lg">close</span>
            </button>
          </div>

          <div class="px-6 py-5 space-y-4">
            <div v-if="errorMsg" class="flex items-start gap-2.5 p-3.5 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl">
              <span class="select-none material-symbols-outlined text-red-500 text-sm mt-0.5">error</span>
              <p class="text-xs text-red-700 dark:text-red-400 font-medium">{{ errorMsg }}</p>
            </div>

            <div>
              <label class="text-xs font-bold mb-1.5 flex items-center gap-1.5">
                <span class="w-2 h-2 rounded-full bg-blue-400"></span>
                <span class="text-slate-700 dark:text-slate-300">IP Kampus (DHCP /22)</span>
              </label>
              <input v-model="formNetwork.ip_kampus" type="text" placeholder="192.168.x.x"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              <p class="text-[10px] text-slate-400 mt-1 ml-1">Format: 192.168.x.x</p>
            </div>
            <div>
              <label for="ip_privat" class="text-xs font-bold mb-1.5 flex items-center gap-1.5">
                <span class="w-2 h-2 rounded-full bg-slate-400"></span>
                <span class="text-slate-700 dark:text-slate-300">IP Privat (pfSense /8)</span>
              </label>
              <input id="ip_privat" v-model="formNetwork.ip_privat" type="text" placeholder="10.0.x.x"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
            </div>
            <div>
              <label class="text-xs font-bold mb-1.5 flex items-center gap-1.5">
                <span class="w-2 h-2 rounded-full bg-violet-400"></span>
                <span class="text-slate-700 dark:text-slate-300">IP Tailscale (100.x.x.x)</span>
              </label>
              <input v-model="formNetwork.ip_tailscale" type="text" placeholder="100.x.x.x"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
            </div>
            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Tailscale Hostname</label>
              <input v-model="formNetwork.tailscale_hostname" type="text" placeholder="vm-webserver-01"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
            </div>
          </div>

          <div class="flex gap-3 px-6 py-4 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-100 dark:border-slate-800">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">Batal</button>
            <button @click="updateNetwork" :disabled="isSubmitting"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-violet-600 hover:bg-violet-700 disabled:opacity-50 text-white text-sm font-bold transition-all">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>save</span>
              {{ isSubmitting ? 'Menyimpan...' : 'Simpan Network' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- ── Modal: Power Confirm ──────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'power-confirm' && powerTarget"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-md bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div class="px-6 py-8 flex flex-col items-center text-center">
            <div :class="['w-14 h-14 rounded-2xl flex items-center justify-center mb-4',
              ['stop', 'shutdown'].includes(powerTarget.action) ? 'bg-red-100 dark:bg-red-900/30'
              : powerTarget.action === 'reboot' ? 'bg-amber-100 dark:bg-amber-900/30'
              : 'bg-emerald-100 dark:bg-emerald-900/30']">
              <span :class="['material-symbols-outlined text-2xl',
                ['stop', 'shutdown'].includes(powerTarget.action) ? 'text-red-600 dark:text-red-400'
                : powerTarget.action === 'reboot' ? 'text-amber-600 dark:text-amber-400'
                : 'text-emerald-600 dark:text-emerald-400']">
                {{ powerTarget.action === 'wake_up' || powerTarget.action === 'start' ? 'power_settings_new'
                  : powerTarget.action === 'reboot' ? 'restart_alt' : 'stop_circle' }}
              </span>
            </div>
            <h3 class="font-black text-slate-900 dark:text-white text-base mb-2">
              {{ {
                wake_up: 'Wake-on-LAN?',
                start: 'Start VM?',
                stop: 'Force Stop VM?',
                reboot: 'Reboot VM?',
                reset: 'Hard Reset?',
                suspend: 'Suspend ke RAM?',
                shutdown: 'Graceful Shutdown?'
              }[powerTarget.action] }}
            </h3>
            <p class="text-sm text-slate-500 dark:text-slate-400 leading-relaxed">
              Eksekusi <strong class="text-slate-700 dark:text-slate-300">{{ powerTarget.action.replace('_', ' ').toUpperCase() }}</strong>
              pada aset <strong class="text-slate-700 dark:text-slate-300">"{{ powerTarget.asset.hostname }}"</strong>.
            </p>
            <div v-if="powerTarget.action === 'wake_up'" class="mt-3 px-4 py-2.5 bg-emerald-50 dark:bg-emerald-900/20 rounded-xl w-full">
              <p class="text-xs text-emerald-700 dark:text-emerald-400 font-mono">
                Magic Packet → {{ powerTarget.asset.mac_address ?? 'MAC belum diset' }}
              </p>
            </div>
            <div v-if="powerTarget.action === 'shutdown'" class="mt-3 px-4 py-2.5 bg-slate-50 dark:bg-slate-800 rounded-xl w-full">
              <p class="text-xs text-slate-500 font-mono">
                SSH → {{ powerTarget.asset.network_interface?.ip_privat
                  ?? powerTarget.asset.network_interface?.ip_tailscale
                  ?? 'IP belum dikonfigurasi' }}
              </p>
            </div>
          </div>
          <div class="flex gap-3 px-6 pb-6">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">Batal</button>
            <button @click="executePower" :disabled="isSubmitting"
              :class="['flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-white text-sm font-bold transition-all disabled:opacity-50',
                ['stop', 'shutdown'].includes(powerTarget.action) ? 'bg-red-600 hover:bg-red-700'
                : powerTarget.action === 'reboot' ? 'bg-amber-500 hover:bg-amber-600'
                : 'bg-emerald-600 hover:bg-emerald-700']">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              {{ isSubmitting ? 'Memproses...' : 'Ya, Eksekusi' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- ── Modal: Bulk Power ─────────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'bulk-power'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-md bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div class="flex items-center justify-between px-6 py-5 border-b border-slate-100 dark:border-slate-800">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-xl bg-amber-100 dark:bg-amber-900/30 flex items-center justify-center">
                <span class="select-none material-symbols-outlined text-amber-600 dark:text-amber-400 text-lg">bolt</span>
              </div>
              <div>
                <h3 class="font-black text-slate-900 dark:text-white text-sm">Bulk Power Action</h3>
                <p class="text-[10px] text-slate-400">{{ selectedAssets.size }} aset dipilih</p>
              </div>
            </div>
            <button @click="closeModal" class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 transition-colors">
              <span class="select-none material-symbols-outlined text-lg">close</span>
            </button>
          </div>
          <div class="px-6 py-5">
            <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-3">Pilih Aksi</label>
            <div class="grid grid-cols-2 gap-2">
              <button v-for="act in (['wake_up', 'start', 'stop', 'shutdown'] as PowerAction[])" :key="act"
                @click="bulkAction = act"
                :class="['flex items-center gap-2 p-3 rounded-xl border-2 transition-all text-xs font-bold',
                  bulkAction === act
                    ? act === 'wake_up' || act === 'start' ? 'border-emerald-500 bg-emerald-50 dark:bg-emerald-900/20 text-emerald-700 dark:text-emerald-400'
                      : 'border-red-500 bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400'
                    : 'border-slate-200 dark:border-slate-700 text-slate-500']">
                <span class="select-none material-symbols-outlined text-base">
                  {{ act === 'wake_up' || act === 'start' ? 'power_settings_new' : 'stop_circle' }}
                </span>
                {{ { wake_up: 'Wake Up', start: 'Start', stop: 'Force Stop', shutdown: 'Shutdown', reboot: 'Reboot', reset: 'Reset', suspend: 'Suspend' }[act] }}
              </button>
            </div>
            <div class="mt-4 p-3 bg-amber-50 dark:bg-amber-900/20 rounded-xl">
              <p class="text-xs text-amber-700 dark:text-amber-400 font-medium">
                Aksi akan dikirim ke <strong>{{ selectedAssets.size }}</strong> aset secara paralel.
              </p>
            </div>
          </div>
          <div class="flex gap-3 px-6 pb-6">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">Batal</button>
            <button @click="executeBulkPower" :disabled="isSubmitting"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-600 disabled:opacity-50 text-white text-sm font-bold transition-all">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>bolt</span>
              {{ isSubmitting ? 'Mengeksekusi...' : `Eksekusi ${selectedAssets.size} Aset` }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- ── Modal: Sync Confirm ───────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'sync-confirm'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-md bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div class="px-6 py-8 flex flex-col items-center text-center">
            <div class="w-14 h-14 rounded-2xl bg-primary/10 flex items-center justify-center mb-4">
              <span class="select-none material-symbols-outlined text-2xl text-primary" :class="isSyncing ? 'animate-spin' : ''">sync</span>
            </div>
            <h3 class="font-black text-slate-900 dark:text-white text-base mb-2">Sync dari Proxmox</h3>
            <p class="text-sm text-slate-500 dark:text-slate-400 leading-relaxed">
              Tarik semua VM & LXC dari seluruh node Proxmox ke database Nexus-SI. Aset baru akan ditambahkan, aset lama diperbarui statusnya.
            </p>
          </div>
          <div class="flex gap-3 px-6 pb-6">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">Batal</button>
            <button @click="syncProxmox" :disabled="isSyncing"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-primary hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-bold transition-all">
              <span v-if="isSyncing" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>sync</span>
              {{ isSyncing ? 'Syncing...' : 'Mulai Sync' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- ── Modal: Add Schedule ───────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'add-schedule'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-lg bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div class="flex items-center justify-between px-6 py-5 border-b border-slate-100 dark:border-slate-800">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-xl bg-primary/10 flex items-center justify-center">
                <span class="select-none material-symbols-outlined text-primary text-lg">schedule</span>
              </div>
              <div>
                <h3 class="font-black text-slate-900 dark:text-white text-sm">Buat Jadwal Power Otomatis</h3>
                <p class="text-[10px] text-slate-400">Cron-based scheduled power management</p>
              </div>
            </div>
            <button @click="closeModal" class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400">
              <span class="select-none material-symbols-outlined text-lg">close</span>
            </button>
          </div>

          <div class="px-6 py-5 space-y-4">
            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Nama Jadwal <span class="text-red-500">*</span></label>
              <input v-model="formSchedule.name" type="text" placeholder="Hidupkan Lab Pagi"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-2">Aksi</label>
              <div class="grid grid-cols-2 gap-2">
                <button v-for="act in ['wake_up', 'shutdown']" :key="act"
                  @click="formSchedule.action = act"
                  :class="['flex items-center gap-2 p-3 rounded-xl border-2 transition-all text-xs font-bold',
                    formSchedule.action === act
                      ? act === 'wake_up' ? 'border-emerald-500 bg-emerald-50 dark:bg-emerald-900/20 text-emerald-700 dark:text-emerald-400'
                        : 'border-red-500 bg-red-50 dark:bg-red-900/20 text-red-700 dark:text-red-400'
                      : 'border-slate-200 dark:border-slate-700 text-slate-500']">
                  <span class="select-none material-symbols-outlined text-base">{{ act === 'wake_up' ? 'power_settings_new' : 'stop_circle' }}</span>
                  {{ act === 'wake_up' ? 'Wake Up' : 'Shutdown' }}
                </button>
              </div>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Cron Expression <span class="text-red-500">*</span></label>
              <input v-model="formSchedule.cron_expression" type="text" placeholder="0 7 * * 1-5"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm font-mono text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              <div class="mt-2 flex flex-wrap gap-2">
                <button v-for="preset in [
                  { label: 'Setiap hari kerja 07:00', value: '0 7 * * 1-5' },
                  { label: 'Setiap hari 22:00', value: '0 22 * * *' },
                  { label: 'Senin 07:00', value: '0 7 * * 1' },
                  { label: 'Setiap hari 06:30', value: '30 6 * * *' },
                ]" :key="preset.value"
                  @click="formSchedule.cron_expression = preset.value"
                  class="text-[10px] px-2.5 py-1 rounded-lg bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 hover:bg-primary/10 hover:text-primary transition-all font-bold cursor-pointer">
                  {{ preset.label }}
                </button>
              </div>
            </div>

            <div v-if="formSchedule.asset_ids.length > 0" class="p-3 bg-slate-50 dark:bg-slate-800 rounded-xl">
              <p class="text-xs text-slate-600 dark:text-slate-400 font-medium">
                <span class="font-black text-primary">{{ formSchedule.asset_ids.length }}</span> aset dipilih dari Asset Management.
              </p>
            </div>
            <div v-else class="p-3 bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800/50 rounded-xl">
              <p class="text-xs text-amber-700 dark:text-amber-400 font-medium">
                Pilih aset di tab Assets terlebih dahulu, atau jadwal akan diterapkan ke semua aset yang relevan.
              </p>
            </div>
          </div>

          <div class="flex gap-3 px-6 py-4 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-100 dark:border-slate-800">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">Batal</button>
            <button @click="createSchedule" :disabled="isSubmitting || !formSchedule.name || !formSchedule.cron_expression"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-primary hover:bg-blue-700 disabled:opacity-50 text-white text-sm font-bold transition-all">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>schedule</span>
              {{ isSubmitting ? 'Menyimpan...' : 'Buat Jadwal' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

  </div>
</template>

<style scoped>
.toast-enter-active, .toast-leave-active { transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1); }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateY(-12px) scale(0.95); }
.fade-enter-active, .fade-leave-active { transition: opacity 0.2s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
.slide-up-enter-active { transition: all 0.25s cubic-bezier(0.34, 1.56, 0.64, 1); }
.slide-up-leave-active { transition: all 0.15s ease-in; }
.slide-up-enter-from { opacity: 0; transform: translateY(16px) scale(0.98); }
.slide-up-leave-to { opacity: 0; transform: translateY(8px) scale(0.98); }
</style>