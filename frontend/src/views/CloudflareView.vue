<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import axios from 'axios'

interface User {
  id: string;
  github_username: string;
  display_name: string | null;
  avatar_url: string | undefined;
  role: 'admin' | 'user';
  is_active: boolean;
  last_login: string | null;
  updated_at: string;
}

// Tambahkan <User[]> agar TypeScript tahu ini array User
const users = ref<User[]>([]);
// ─────────────────────────────────────────────
// Types
// ─────────────────────────────────────────────
// const users = ref([]) // Daftar semua user dari API
const searchQuery = ref('')
const isDropdownOpen = ref(false)

// Fungsi ambil data user (pastikan ini dipanggil di onMounted)
const fetchUsers = async () => {
  const token = localStorage.getItem('auth_token')
  const res = await fetch("https://api-nexus.61262.online/api/v1/users", {
    headers: { 'Authorization': `Bearer ${token}` }
  })
  users.value = await res.json()
}

// Logika filter pencarian
const filteredUsers = computed(() => {
  if (!searchQuery.value) return users.value
  return users.value.filter(u => 
    // Hati-hati typo di 'display_name' atau 'github_username'
    u.display_name?.toLowerCase().includes(searchQuery.value.toLowerCase()) ||
    u.github_username.toLowerCase().includes(searchQuery.value.toLowerCase())
  )
})

// Fungsi pilih user
const selectUser = (user: any) => {
  formPermission.value.user_id = user.id
  searchQuery.value = user.display_name || user.github_username
  isDropdownOpen.value = false
}

interface Tunnel {
  id: string
  cf_tunnel_id: string
  name: string
  root_domain: string
  status: 'active' | 'inactive' | 'degraded'
  description: string | null
  created_at: string
}

interface Permission {
  id: string
  user_id: string
  tunnel_id: string
  granted_by_admin_id: string
  max_subdomains: number
  is_active: boolean
  granted_at: string
  revoked_at: string | null
  notes: string | null
}

interface SubdomainRecord {
  id: string
  user_id: string
  tunnel_id: string
  subdomain: string
  target_internal_ip: string
  target_port: number
  public_url: string | null
  status: 'exposed' | 'revoked'
  uptime_percentage: number | null
  created_at: string
  revoked_at: string | null
}

type ModalType = 'create-tunnel' | 'grant-access' | 'expose-service' | 'delete-confirm' | 'revoke-confirm' | null

// ─────────────────────────────────────────────
// API Config
// ─────────────────────────────────────────────

// const api = axios.create({
//   baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
//   headers: {
//     'Content-Type': 'application/json',
//     // Authorization: `Bearer ${localStorage.getItem('nexus_token')}`,
//   },
// })

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL ?? 'http://localhost:8000',
  headers: { 'Content-Type': 'application/json' },
})

// Tambah ini — token diambil setiap kali request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

// ─────────────────────────────────────────────
// State
// ─────────────────────────────────────────────

const tunnels = ref<Tunnel[]>([])
const permissions = ref<Permission[]>([])
const services = ref<SubdomainRecord[]>([])

const isLoading = ref(false)
const isSubmitting = ref(false)
const errorMsg = ref<string | null>(null)
const successMsg = ref<string | null>(null)

const activeModal = ref<ModalType>(null)
const confirmTarget = ref<{ type: 'delete-tunnel' | 'revoke-permission' | 'revoke-service'; id: string; label: string } | null>(null)
const activeTab = ref<'tunnels' | 'permissions' | 'services'>('tunnels')

// Form: Create Tunnel
const formTunnel = ref({
  cf_tunnel_id: '',
  name: '',
  root_domain: '',
  description: '',
})

// Form: Grant Permission
const formPermission = ref({
  user_id: '',
  tunnel_id: '',
  max_subdomains: 2,
  notes: '',
})

// Form: Expose Service
const formService = ref({
  tunnel_id: '',
  subdomain: '',
  target_internal_ip: '',
  target_port: 80,
  asset_id: '',
})

// ─────────────────────────────────────────────
// Computed
// ─────────────────────────────────────────────

const stats = computed(() => ({
  total: tunnels.value.length,
  active: tunnels.value.filter((t) => t.status === 'active').length,
  degraded: tunnels.value.filter((t) => t.status === 'degraded').length,
  exposed: services.value.filter((s) => s.status === 'exposed').length,
}))

const statusLabel: Record<string, string> = {
  active: 'Active',
  inactive: 'Inactive',
  degraded: 'Degraded',
  exposed: 'Exposed',
  revoked: 'Revoked',
}

// ─────────────────────────────────────────────
// Helpers
// ─────────────────────────────────────────────



function notify(msg: string, type: 'success' | 'error' = 'success') {
  if (type === 'success') {
    successMsg.value = msg
    setTimeout(() => (successMsg.value = null), 3500)
  } else {
    errorMsg.value = msg
    setTimeout(() => (errorMsg.value = null), 4000)
  }
}

function formatDate(iso: string) {
  return new Date(iso).toLocaleDateString('id-ID', { day: '2-digit', month: 'short', year: 'numeric' })
}

function openModal(type: ModalType) {
  activeModal.value = type
  errorMsg.value = null
}

function closeModal() {
  activeModal.value = null
  confirmTarget.value = null
  errorMsg.value = null
  // Reset forms
  formTunnel.value = { cf_tunnel_id: '', name: '', root_domain: '', description: '' }
  formPermission.value = { user_id: '', tunnel_id: '', max_subdomains: 2, notes: '' }
  formService.value = { tunnel_id: '', subdomain: '', target_internal_ip: '', target_port: 80, asset_id: '' }
}

// ─────────────────────────────────────────────
// API Calls — Tunnels
// ─────────────────────────────────────────────

async function fetchTunnels() {
  isLoading.value = true
  try {
    const { data } = await api.get<Tunnel[]>('/api/v1/tunnels')
    tunnels.value = data
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal memuat data tunnel.', 'error')
  } finally {
    isLoading.value = false
  }
}

async function createTunnel() {
  isSubmitting.value = true
  try {
    const { data } = await api.post<Tunnel>('/api/v1/tunnels', formTunnel.value)
    tunnels.value.unshift(data)
    closeModal()
    notify(`Tunnel "${data.name}" berhasil didaftarkan.`)
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal membuat tunnel.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

async function deleteTunnel(tunnelId: string, name: string) {
  confirmTarget.value = { type: 'delete-tunnel', id: tunnelId, label: name }
  activeModal.value = 'delete-confirm'
}

async function confirmDelete() {
  if (!confirmTarget.value) return
  const target = confirmTarget.value  // ← tambah ini
  isSubmitting.value = true
  try {
    if (target.type === 'delete-tunnel') {
      await api.delete(`/api/v1/tunnels/${target.id}`)
      tunnels.value = tunnels.value.filter((t) => t.id !== target.id)
      notify(`Tunnel "${target.label}" berhasil dihapus.`)
    } else if (target.type === 'revoke-permission') {
      await api.post(`/api/v1/access/revoke/${target.id}`)
      const idx = permissions.value.findIndex((p) => p.id === target.id)
      if (idx !== -1) permissions.value[idx]!.is_active = false
      notify('Akses berhasil dicabut.')
    } else if (target.type === 'revoke-service') {
      await api.delete(`/api/v1/services/${target.id}/revoke`)
      const idx = services.value.findIndex((s) => s.id === target.id)
      if (idx !== -1) services.value[idx]!.status = 'revoked'
      notify(`Layanan "${target.label}" berhasil dicabut.`)
    }
    closeModal()
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Aksi gagal.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

// ─────────────────────────────────────────────
// API Calls — Permissions
// ─────────────────────────────────────────────

async function fetchPermissions() {
  try {
    const { data } = await api.get<Permission[]>('/api/v1/access/permissions')
    permissions.value = data
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal memuat permissions.', 'error')
  }
}

async function grantAccess() {
  isSubmitting.value = true
  try {
    const { data } = await api.post<Permission>('/api/v1/access/grant', formPermission.value)
    permissions.value.unshift(data)
    closeModal()
    notify('Akses tunnel berhasil didelegasikan.')
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal mendelegasikan akses.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

// ─────────────────────────────────────────────
// API Calls — Services
// ─────────────────────────────────────────────

async function fetchServices() {
  try {
    const { data } = await api.get<SubdomainRecord[]>('/api/v1/services')
    services.value = data
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal memuat services.', 'error')
  }
}

async function exposeService() {
  isSubmitting.value = true
  try {
    const payload = {
      ...formService.value,
      asset_id: formService.value.asset_id || undefined,
    }
    const { data } = await api.post<SubdomainRecord>('/api/v1/services/expose', payload)
    services.value.unshift(data)
    closeModal()
    notify(`Layanan berhasil di-expose ke ${data.public_url}`)
  } catch (e: any) {
    notify(e?.response?.data?.error ?? 'Gagal expose layanan.', 'error')
  } finally {
    isSubmitting.value = false
  }
}

function openRevokeService(id: string, subdomain: string) {
  confirmTarget.value = { type: 'revoke-service', id, label: subdomain }
  activeModal.value = 'revoke-confirm'
}

function openRevokePermission(id: string, label: string) {
  confirmTarget.value = { type: 'revoke-permission', id, label }
  activeModal.value = 'revoke-confirm'
}

// ─────────────────────────────────────────────
// Init
// ─────────────────────────────────────────────

onMounted(async () => {
  await Promise.all([fetchTunnels(), fetchPermissions(), fetchServices(),fetchUsers()])
})
</script>

<template>
  <div class="p-6">

    <!-- ── Toast Notifications ───────────────── -->
    <Transition name="toast">
      <div v-if="successMsg"
        class="fixed top-6 right-6 z-[100] flex items-center gap-3 px-5 py-3.5 bg-emerald-600 text-white rounded-2xl shadow-2xl shadow-emerald-900/30 font-semibold text-sm">
        <span class="select-none material-symbols-outlined text-base">check_circle</span>
        {{ successMsg }}
      </div>
    </Transition>
    <Transition name="toast">
      <div v-if="errorMsg && !activeModal"
        class="fixed top-6 right-6 z-[100] flex items-center gap-3 px-5 py-3.5 bg-red-600 text-white rounded-2xl shadow-2xl shadow-red-900/30 font-semibold text-sm">
        <span class="select-none material-symbols-outlined text-base">error</span>
        {{ errorMsg }}
      </div>
    </Transition>

    <!-- ── Page Header ───────────────────────── -->
    <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-8">
      <div>
        <div class="flex items-center gap-3 mb-1">
          <div class="w-9 h-9 rounded-xl bg-primary/10 dark:bg-blue-900/40 flex items-center justify-center">
            <span class="select-none material-symbols-outlined text-primary text-lg">cloud_sync</span>
          </div>
          <h2 class="text-2xl font-black tracking-tight text-slate-900 dark:text-white">Cloudflare Tunnels</h2>
        </div>
        <p class="text-slate-500 dark:text-slate-400 text-sm ml-12">Manage Zero Trust tunnels, delegasikan akses, dan expose layanan ke internet.</p>
      </div>

      <!-- Action Buttons -->
      <div class="flex gap-2 ml-12 sm:ml-0">
        <button @click="openModal('grant-access')"
          class="flex items-center gap-1.5 px-4 py-2.5 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 rounded-xl font-bold text-sm transition-all">
          <span class="select-none material-symbols-outlined text-sm">key</span>
          Grant Access
        </button>
        <button @click="openModal('expose-service')"
          class="flex items-center gap-1.5 px-4 py-2.5 bg-slate-100 dark:bg-slate-800 hover:bg-slate-200 dark:hover:bg-slate-700 text-slate-700 dark:text-slate-300 rounded-xl font-bold text-sm transition-all">
          <span class="select-none material-symbols-outlined text-sm">rocket_launch</span>
          Expose Service
        </button>
        <button @click="openModal('create-tunnel')"
          class="flex items-center gap-1.5 px-4 py-2.5 bg-primary hover:bg-blue-700 text-white rounded-xl font-bold text-sm shadow-lg shadow-primary/25 hover:shadow-primary/40 hover:-translate-y-0.5 active:translate-y-0 transition-all">
          <span class="select-none material-symbols-outlined text-sm">add</span>
          Add Tunnel
        </button>
      </div>
    </div>

    <!-- ── Stats Row ─────────────────────────── -->
    <div class="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-7">
      <div class="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Total Tunnels</p>
        <p class="text-3xl font-black text-primary dark:text-blue-400">{{ String(stats.total).padStart(2, '0') }}</p>
      </div>
      <div class="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Active</p>
        <p class="text-3xl font-black text-emerald-600 dark:text-emerald-400">{{ String(stats.active).padStart(2, '0') }}</p>
      </div>
      <div class="bg-white dark:bg-slate-900 p-5 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm">
        <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Degraded</p>
        <p class="text-3xl font-black" :class="stats.degraded > 0 ? 'text-amber-500' : 'text-slate-300 dark:text-slate-700'">
          {{ String(stats.degraded).padStart(2, '0') }}
        </p>
      </div>
      <div class="relative bg-primary dark:bg-blue-900 p-5 rounded-2xl shadow-lg shadow-primary/20 text-white overflow-hidden group">
        <div class="relative z-10">
          <p class="text-[10px] font-black text-blue-200 uppercase tracking-widest mb-2">Exposed Services</p>
          <p class="text-3xl font-black">{{ String(stats.exposed).padStart(2, '0') }}</p>
        </div>
        <span class="select-none material-symbols-outlined absolute -right-3 -bottom-3 text-[80px] opacity-10 group-hover:rotate-12 transition-transform duration-700">rocket_launch</span>
      </div>
    </div>

    <!-- ── Tabs ──────────────────────────────── -->
    <div class="flex gap-1 mb-5 p-1 bg-slate-100 dark:bg-slate-800/60 rounded-xl w-fit">
      <button v-for="tab in (['tunnels', 'permissions', 'services'] as const)" :key="tab"
        @click="activeTab = tab"
        :class="['px-5 py-2 rounded-lg text-sm font-bold capitalize transition-all',
          activeTab === tab
            ? 'bg-white dark:bg-slate-900 text-primary shadow-sm'
            : 'text-slate-500 dark:text-slate-400 hover:text-slate-700 dark:hover:text-slate-200']">
        {{ tab === 'permissions' ? 'RBAC' : tab.charAt(0).toUpperCase() + tab.slice(1) }}
        <span v-if="tab === 'tunnels'" class="ml-1.5 text-[10px] bg-primary/10 text-primary px-1.5 py-0.5 rounded-full">{{ tunnels.length }}</span>
        <span v-if="tab === 'permissions'" class="ml-1.5 text-[10px] bg-amber-100 dark:bg-amber-900/30 text-amber-600 dark:text-amber-400 px-1.5 py-0.5 rounded-full">{{ permissions.filter(p => p.is_active).length }}</span>
        <span v-if="tab === 'services'" class="ml-1.5 text-[10px] bg-emerald-100 dark:bg-emerald-900/30 text-emerald-600 dark:text-emerald-400 px-1.5 py-0.5 rounded-full">{{ services.filter(s => s.status === 'exposed').length }}</span>
      </button>
    </div>

    <!-- ── Loading Skeleton ──────────────────── -->
    <div v-if="isLoading" class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
      <div v-for="i in 3" :key="i" class="flex items-center gap-4 px-8 py-6 border-b border-slate-100 dark:border-slate-800 last:border-0">
        <div class="w-10 h-10 rounded-xl bg-slate-200 dark:bg-slate-700 animate-pulse flex-shrink-0"></div>
        <div class="flex-1 space-y-2">
          <div class="h-3.5 bg-slate-200 dark:bg-slate-700 rounded-full w-40 animate-pulse"></div>
          <div class="h-2.5 bg-slate-100 dark:bg-slate-800 rounded-full w-64 animate-pulse"></div>
        </div>
        <div class="h-6 w-16 bg-slate-100 dark:bg-slate-800 rounded-full animate-pulse"></div>
      </div>
    </div>

    <!-- ═══════════════════════════════════════ -->
    <!-- TAB: TUNNELS                            -->
    <!-- ═══════════════════════════════════════ -->
    <div v-else-if="activeTab === 'tunnels'">

      <!-- Empty state -->
      <div v-if="tunnels.length === 0"
        class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 py-20 flex flex-col items-center gap-4">
        <div class="w-16 h-16 rounded-2xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
          <span class="select-none material-symbols-outlined text-3xl text-slate-400">cloud_off</span>
        </div>
        <div class="text-center">
          <p class="font-bold text-slate-700 dark:text-slate-300 mb-1">Belum ada tunnel</p>
          <p class="text-sm text-slate-400">Daftarkan Cloudflare Tunnel pertama Anda.</p>
        </div>
        <button @click="openModal('create-tunnel')"
          class="flex items-center gap-2 px-5 py-2.5 bg-primary text-white rounded-xl font-bold text-sm mt-2 hover:-translate-y-0.5 transition-all shadow-lg shadow-primary/25">
          <span class="select-none material-symbols-outlined text-sm">add</span>
          Add Tunnel
        </button>
      </div>

      <!-- Tunnels Table -->
      <div v-else class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <table class="w-full text-left">
          <thead>
            <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Tunnel</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Root Domain</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">CF Tunnel ID</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Dibuat</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Status</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest text-right">Aksi</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="tunnel in tunnels" :key="tunnel.id"
              class="group hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors">
              <td class="px-6 py-5">
                <div class="flex items-center gap-3">
                  <div class="w-9 h-9 rounded-xl flex-shrink-0 flex items-center justify-center"
                    :class="tunnel.status === 'active' ? 'bg-emerald-100 dark:bg-emerald-900/30' : tunnel.status === 'degraded' ? 'bg-amber-100 dark:bg-amber-900/30' : 'bg-slate-100 dark:bg-slate-800'">
                    <span class="select-none material-symbols-outlined text-lg"
                      :class="tunnel.status === 'active' ? 'text-emerald-600 dark:text-emerald-400' : tunnel.status === 'degraded' ? 'text-amber-600 dark:text-amber-400' : 'text-slate-400'">
                      {{ tunnel.status === 'active' ? 'cloud_done' : tunnel.status === 'degraded' ? 'cloud_alert' : 'cloud_off' }}
                    </span>
                  </div>
                  <div>
                    <p class="text-sm font-bold text-slate-900 dark:text-white leading-none mb-1">{{ tunnel.name }}</p>
                    <p class="text-[10px] text-slate-400 font-medium line-clamp-1 max-w-[200px]">{{ tunnel.description ?? '—' }}</p>
                  </div>
                </div>
              </td>
              <td class="px-6 py-5">
                <a :href="`https://${tunnel.root_domain}`" target="_blank"
                  class="flex items-center gap-1 text-sm font-mono text-primary dark:text-blue-400 hover:underline">
                  {{ tunnel.root_domain }}
                  <span class="select-none material-symbols-outlined text-xs opacity-0 group-hover:opacity-100 transition-opacity">open_in_new</span>
                </a>
              </td>
              <td class="px-6 py-5">
                <code class="px-2.5 py-1 rounded-lg text-[10px] font-mono bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-700">
                  {{ tunnel.cf_tunnel_id.slice(0, 8) }}…
                </code>
              </td>
              <td class="px-6 py-5 text-xs text-slate-500 dark:text-slate-400 font-medium">
                {{ formatDate(tunnel.created_at) }}
              </td>
              <td class="px-6 py-5">
                <div :class="['inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-black uppercase tracking-tight',
                  tunnel.status === 'active' ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400'
                  : tunnel.status === 'degraded' ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/30 dark:text-amber-400'
                  : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400']">
                  <span :class="['w-1.5 h-1.5 rounded-full flex-shrink-0',
                    tunnel.status === 'active' ? 'bg-emerald-500 animate-pulse'
                    : tunnel.status === 'degraded' ? 'bg-amber-500 animate-pulse'
                    : 'bg-slate-400']"></span>
                  {{ statusLabel[tunnel.status] ?? tunnel.status }}
                </div>
              </td>
              <td class="px-6 py-5">
                <div class="flex justify-end gap-1">
                  <!-- Grant Access shortcut -->
                  <button
                    @click="() => { formPermission.tunnel_id = tunnel.id; openModal('grant-access') }"
                    title="Grant access ke user"
                    class="p-2 rounded-lg text-slate-400 hover:text-primary hover:bg-primary/10 transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[18px]">key</span>
                  </button>
                  <!-- Expose Service shortcut -->
                  <button
                    @click="() => { formService.tunnel_id = tunnel.id; openModal('expose-service') }"
                    title="Expose layanan via tunnel ini"
                    class="p-2 rounded-lg text-slate-400 hover:text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-900/20 transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[18px]">rocket_launch</span>
                  </button>
                  <!-- Delete -->
                  <button
                    @click="deleteTunnel(tunnel.id, tunnel.name)"
                    title="Hapus tunnel"
                    class="p-2 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all opacity-0 group-hover:opacity-100">
                    <span class="select-none material-symbols-outlined text-[18px]">delete</span>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- ═══════════════════════════════════════ -->
    <!-- TAB: PERMISSIONS / RBAC                 -->
    <!-- ═══════════════════════════════════════ -->
    <div v-else-if="activeTab === 'permissions'">
      <div v-if="permissions.length === 0"
        class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 py-20 flex flex-col items-center gap-4">
        <div class="w-16 h-16 rounded-2xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
          <span class="select-none material-symbols-outlined text-3xl text-slate-400">key_off</span>
        </div>
        <div class="text-center">
          <p class="font-bold text-slate-700 dark:text-slate-300 mb-1">Belum ada delegasi akses</p>
          <p class="text-sm text-slate-400">Grant akses tunnel ke mahasiswa atau dosen.</p>
        </div>
        <button @click="openModal('grant-access')"
          class="flex items-center gap-2 px-5 py-2.5 bg-primary text-white rounded-xl font-bold text-sm mt-2 hover:-translate-y-0.5 transition-all shadow-lg shadow-primary/25">
          <span class="select-none material-symbols-outlined text-sm">key</span>
          Grant Access
        </button>
      </div>

      <div v-else class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <table class="w-full text-left">
          <thead>
            <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">User</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Tunnel</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Kuota</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Granted</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Status</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest text-right">Aksi</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="perm in permissions" :key="perm.id"
              class="group hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors"
              :class="!perm.is_active ? 'opacity-50' : ''">
              <td class="px-6 py-5">
                <code class="text-xs font-mono text-slate-700 dark:text-slate-300">{{ perm.user_id.slice(0, 8) }}…</code>
              </td>
              <td class="px-6 py-5">
                <code class="text-xs font-mono text-slate-700 dark:text-slate-300">{{ perm.tunnel_id.slice(0, 8) }}…</code>
              </td>
              <td class="px-6 py-5">
                <div class="flex items-center gap-2">
                  <div class="w-20 h-1.5 bg-slate-100 dark:bg-slate-800 rounded-full overflow-hidden">
                    <div class="h-full bg-primary rounded-full" :style="{ width: `${(perm.max_subdomains / 20) * 100}%` }"></div>
                  </div>
                  <span class="text-xs font-bold text-slate-700 dark:text-slate-300">{{ perm.max_subdomains }}</span>
                </div>
              </td>
              <td class="px-6 py-5 text-xs text-slate-500 font-medium">{{ formatDate(perm.granted_at) }}</td>
              <td class="px-6 py-5">
                <span :class="['inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-black uppercase',
                  perm.is_active ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400'
                  : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-500']">
                  <span :class="['w-1.5 h-1.5 rounded-full', perm.is_active ? 'bg-emerald-500 animate-pulse' : 'bg-slate-400']"></span>
                  {{ perm.is_active ? 'Active' : 'Revoked' }}
                </span>
              </td>
              <td class="px-6 py-5 text-right">
                <button v-if="perm.is_active"
                  @click="openRevokePermission(perm.id, `user ${perm.user_id.slice(0,8)}`)"
                  title="Cabut akses"
                  class="p-2 rounded-lg text-slate-400 hover:text-red-600 hover:bg-red-50 dark:hover:bg-red-900/20 transition-all opacity-0 group-hover:opacity-100">
                  <span class="select-none material-symbols-outlined text-[18px]">block</span>
                </button>
                <span v-else class="text-xs text-slate-300 dark:text-slate-600 italic">—</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- ═══════════════════════════════════════ -->
    <!-- TAB: SERVICES                           -->
    <!-- ═══════════════════════════════════════ -->
    <div v-else-if="activeTab === 'services'">
      <div v-if="services.length === 0"
        class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 py-20 flex flex-col items-center gap-4">
        <div class="w-16 h-16 rounded-2xl bg-slate-100 dark:bg-slate-800 flex items-center justify-center">
          <span class="select-none material-symbols-outlined text-3xl text-slate-400">rocket_launch</span>
        </div>
        <div class="text-center">
          <p class="font-bold text-slate-700 dark:text-slate-300 mb-1">Belum ada layanan di-expose</p>
          <p class="text-sm text-slate-400">Expose layanan internal Anda ke internet via Cloudflare.</p>
        </div>
        <button @click="openModal('expose-service')"
          class="flex items-center gap-2 px-5 py-2.5 bg-primary text-white rounded-xl font-bold text-sm mt-2 hover:-translate-y-0.5 transition-all shadow-lg shadow-primary/25">
          <span class="select-none material-symbols-outlined text-sm">rocket_launch</span>
          Expose Service
        </button>
      </div>

      <div v-else class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
        <table class="w-full text-left">
          <thead>
            <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Public URL</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Target Internal</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Uptime</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest">Status</th>
              <th class="px-6 py-4 text-[10px] font-black text-slate-400 uppercase tracking-widest text-right">Aksi</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="svc in services" :key="svc.id"
              class="group hover:bg-slate-50/70 dark:hover:bg-slate-800/30 transition-colors"
              :class="svc.status === 'revoked' ? 'opacity-50' : ''">
              <td class="px-6 py-5">
                <div>
                  <a v-if="svc.public_url && svc.status === 'exposed'"
                    :href="svc.public_url" target="_blank"
                    class="flex items-center gap-1 text-sm font-semibold text-primary dark:text-blue-400 hover:underline font-mono">
                    {{ svc.public_url?.replace('https://', '') }}
                    <span class="select-none material-symbols-outlined text-xs">open_in_new</span>
                  </a>
                  <span v-else class="text-sm font-mono text-slate-400 line-through">
                    {{ svc.public_url?.replace('https://', '') ?? '—' }}
                  </span>
                </div>
              </td>
              <td class="px-6 py-5">
                <code class="px-2.5 py-1 rounded-lg text-[10px] font-mono bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400 border border-slate-200 dark:border-slate-700">
                  {{ svc.target_internal_ip }}:{{ svc.target_port }}
                </code>
              </td>
              <td class="px-6 py-5">
                <div class="flex items-center gap-2">
                  <!-- Mini uptime bars (Uptime Kuma style) -->
                  <div class="flex gap-0.5 items-end">
                    <div v-for="i in 12" :key="i"
                      :class="['w-1.5 rounded-sm transition-all',
                        i <= Math.round((svc.uptime_percentage != null ? svc.uptime_percentage : 99) / 8.5)
                          ? 'h-3.5 bg-emerald-500'
                          : 'h-2 bg-slate-200 dark:bg-slate-700']">
                    </div>
                  </div>
                  <span class="text-xs font-bold text-slate-600 dark:text-slate-400">
                    {{ svc.uptime_percentage != null ? (svc.uptime_percentage as number) + '%' : '—' }}
                  </span>
                </div>
              </td>
              <td class="px-6 py-5">
                <span :class="['inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[10px] font-black uppercase',
                  svc.status === 'exposed' ? 'bg-emerald-100 text-emerald-800 dark:bg-emerald-900/30 dark:text-emerald-400'
                  : 'bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-500']">
                  <span :class="['w-1.5 h-1.5 rounded-full', svc.status === 'exposed' ? 'bg-emerald-500 animate-pulse' : 'bg-slate-400']"></span>
                  {{ statusLabel[svc.status] ?? svc.status }}
                </span>
              </td>
              <td class="px-6 py-5 text-right">
                <button v-if="svc.status === 'exposed'"
                  @click="openRevokeService(svc.id, svc.subdomain)"
                  title="Cabut expose layanan"
                  class="inline-flex items-center gap-1.5 px-3 py-1.5 text-xs font-bold text-red-600 bg-red-50 dark:bg-red-900/20 hover:bg-red-100 dark:hover:bg-red-900/40 rounded-lg transition-all opacity-0 group-hover:opacity-100">
                  <span class="select-none material-symbols-outlined text-sm">link_off</span>
                  Revoke
                </button>
                <span v-else class="text-xs text-slate-300 dark:text-slate-600 italic">revoked</span>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>


    <!-- ═══════════════════════════════════════ -->
    <!-- MODALS                                  -->
    <!-- ═══════════════════════════════════════ -->

    <!-- Backdrop -->
    <Transition name="fade">
      <div v-if="activeModal" @click="closeModal"
        class="fixed inset-0 z-40 bg-black/50 backdrop-blur-sm"></div>
    </Transition>

    <!-- ── Modal: Create Tunnel ─────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'create-tunnel'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-lg bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <!-- Modal Header -->
          <div class="flex items-center justify-between px-6 py-5 border-b border-slate-100 dark:border-slate-800">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-xl bg-primary/10 flex items-center justify-center">
                <span class="select-none material-symbols-outlined text-primary text-lg">cloud_sync</span>
              </div>
              <div>
                <h3 class="font-black text-slate-900 dark:text-white text-sm">Daftarkan Tunnel Baru</h3>
                <p class="text-[10px] text-slate-400">Cloudflare Zero Trust Tunnel</p>
              </div>
            </div>
            <button @click="closeModal" class="p-2 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-400 transition-colors">
              <span class="select-none material-symbols-outlined text-lg">close</span>
            </button>
          </div>

          <!-- Modal Body -->
          <div class="px-6 py-5 space-y-4">
            <!-- Error inline -->
            <div v-if="errorMsg" class="flex items-start gap-2.5 p-3.5 bg-red-50 dark:bg-red-900/20 border border-red-200 dark:border-red-800 rounded-xl">
              <span class="select-none material-symbols-outlined text-red-500 text-sm mt-0.5">error</span>
              <p class="text-xs text-red-700 dark:text-red-400 font-medium">{{ errorMsg }}</p>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Cloudflare Tunnel ID <span class="text-red-500">*</span></label>
              <input v-model="formTunnel.cf_tunnel_id" type="text" placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white font-mono focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              <p class="text-[10px] text-slate-400 mt-1">UUID Tunnel dari dashboard Cloudflare Zero Trust.</p>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Nama Tunnel <span class="text-red-500">*</span></label>
              <input v-model="formTunnel.name" type="text" placeholder="Tunnel Lab SI Utama"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Root Domain <span class="text-red-500">*</span></label>
              <div class="relative">
                <span class="absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400 text-sm">🌐</span>
                <input v-model="formTunnel.root_domain" type="text" placeholder="61262.online"
                  class="w-full pl-9 pr-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white font-mono focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              </div>
              <p class="text-[10px] text-slate-400 mt-1">Subdomain akan dibentuk: <code class="bg-slate-100 dark:bg-slate-800 px-1 rounded">app.{{ formTunnel.root_domain || 'domain.com' }}</code></p>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Deskripsi</label>
              <textarea v-model="formTunnel.description" rows="2" placeholder="Deskripsi singkat tunnel ini..."
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400 resize-none"></textarea>
            </div>
          </div>

          <!-- Modal Footer -->
          <div class="flex gap-3 px-6 py-4 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-100 dark:border-slate-800">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">
              Batal
            </button>
            <button @click="createTunnel" :disabled="isSubmitting || !formTunnel.cf_tunnel_id || !formTunnel.name || !formTunnel.root_domain"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-primary hover:bg-blue-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-bold transition-all">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>add</span>
              {{ isSubmitting ? 'Mendaftarkan...' : 'Daftarkan Tunnel' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- ── Modal: Grant Access ──────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'grant-access'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-lg bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div class="flex items-center justify-between px-6 py-5 border-b border-slate-100 dark:border-slate-800">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-xl bg-amber-100 dark:bg-amber-900/30 flex items-center justify-center">
                <span class="select-none material-symbols-outlined text-amber-600 dark:text-amber-400 text-lg">key</span>
              </div>
              <div>
                <h3 class="font-black text-slate-900 dark:text-white text-sm">Grant Akses Tunnel</h3>
                <p class="text-[10px] text-slate-400">Delegasikan izin ke User (RBAC)</p>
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

            <div class="p-3.5 bg-amber-50 dark:bg-amber-900/20 border border-amber-200 dark:border-amber-800/50 rounded-xl">
              <p class="text-xs text-amber-800 dark:text-amber-300 font-medium">User yang diberi akses bisa langsung membuat subdomain di tunnel yang dipilih sesuai kuota.</p>
            </div>

            <!-- <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">User ID <span class="text-red-500">*</span></label>
              <input v-model="formPermission.user_id" type="text" placeholder="UUID user (dari menu Users)"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white font-mono focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
            </div> -->
            <div class="relative">
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">
                Target User <span class="text-red-500">*</span>
              </label>
              
              <div class="relative">
                <input 
                  v-model="searchQuery"
                  @focus="isDropdownOpen = true"
                  type="text" 
                  placeholder="Cari nama atau username github..."
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all"
                />
                <span class="absolute right-3 top-2.5 material-symbols-outlined text-slate-400">search</span>
              </div>

              <div v-if="isDropdownOpen" 
                class="absolute z-50 w-full mt-2 max-h-60 overflow-y-auto bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-xl">
                
                <ul class="py-2">
                  <li v-for="user in filteredUsers" :key="user.id"
                    @click="selectUser(user)"
                    class="px-4 py-2 hover:bg-slate-100 dark:hover:bg-slate-800 cursor-pointer flex items-center gap-3 transition-colors">
                    
                    <img :src="user.avatar_url || 'https://api.dicebear.com/7.x/avataaars/svg?seed=' + user.github_username" 
                      class="w-6 h-6 rounded-full" />
                    
                    <div class="flex flex-col">
                      <span class="text-sm font-bold text-slate-900 dark:text-white">
                        {{ user.display_name || user.github_username }}
                      </span>
                      <span class="text-[10px] text-slate-500 font-mono">{{ user.id }}</span>
                    </div>
                  </li>

                  <li v-if="filteredUsers.length === 0" class="px-4 py-8 text-center text-slate-400 text-sm">
                    User tidak ditemukan...
                  </li>
                </ul>
              </div>

              <div v-if="isDropdownOpen" @click="isDropdownOpen = false" class="fixed inset-0 z-40"></div>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Tunnel <span class="text-red-500">*</span></label>
              <select v-model="formPermission.tunnel_id"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all">
                <option value="" disabled>Pilih tunnel...</option>
                <option v-for="t in tunnels.filter(t => t.status === 'active')" :key="t.id" :value="t.id">
                  {{ t.name }} ({{ t.root_domain }})
                </option>
              </select>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">
                Kuota Subdomain: <span class="text-primary font-black">{{ formPermission.max_subdomains }}</span>
              </label>
              <input v-model.number="formPermission.max_subdomains" type="range" min="1" max="20"
                class="w-full accent-primary" />
              <div class="flex justify-between text-[10px] text-slate-400 mt-1">
                <span>1</span><span>20</span>
              </div>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Catatan Admin</label>
              <input v-model="formPermission.notes" type="text" placeholder="Contoh: Untuk tugas akhir semester genap"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
            </div>
          </div>

          <div class="flex gap-3 px-6 py-4 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-100 dark:border-slate-800">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">
              Batal
            </button>
            <button @click="grantAccess" :disabled="isSubmitting || !formPermission.user_id || !formPermission.tunnel_id"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-amber-500 hover:bg-amber-600 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-bold transition-all">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>key</span>
              {{ isSubmitting ? 'Mendelegasikan...' : 'Grant Access' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- ── Modal: Expose Service ─────────────── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'expose-service'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-lg bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div class="flex items-center justify-between px-6 py-5 border-b border-slate-100 dark:border-slate-800">
            <div class="flex items-center gap-3">
              <div class="w-9 h-9 rounded-xl bg-emerald-100 dark:bg-emerald-900/30 flex items-center justify-center">
                <span class="select-none material-symbols-outlined text-emerald-600 dark:text-emerald-400 text-lg">rocket_launch</span>
              </div>
              <div>
                <h3 class="font-black text-slate-900 dark:text-white text-sm">Expose Layanan ke Internet</h3>
                <p class="text-[10px] text-slate-400">Via Cloudflare Tunnel Ingress Rule</p>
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

            <!-- Preview URL -->
            <div v-if="formService.subdomain && formService.tunnel_id" class="p-3.5 bg-emerald-50 dark:bg-emerald-900/20 border border-emerald-200 dark:border-emerald-800/50 rounded-xl">
              <p class="text-[10px] text-emerald-700 dark:text-emerald-400 font-bold uppercase tracking-widest mb-1">Preview URL Publik</p>
              <p class="text-sm font-mono font-bold text-emerald-800 dark:text-emerald-300">
                https://{{ formService.subdomain }}.{{ tunnels.find(t => t.id === formService.tunnel_id)?.root_domain ?? 'domain.com' }}
              </p>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Tunnel <span class="text-red-500">*</span></label>
              <select v-model="formService.tunnel_id"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all">
                <option value="" disabled>Pilih tunnel...</option>
                <option v-for="t in tunnels.filter(t => t.status === 'active')" :key="t.id" :value="t.id">
                  {{ t.name }} ({{ t.root_domain }})
                </option>
              </select>
            </div>

            <div>
              <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Subdomain <span class="text-red-500">*</span></label>
              <input v-model="formService.subdomain" type="text" placeholder="tugasakhir"
                class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white font-mono focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              <p class="text-[10px] text-slate-400 mt-1">Tanpa domain. Hanya huruf kecil, angka, dan tanda hubung.</p>
            </div>

            <div class="grid grid-cols-2 gap-3">
              <div>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">IP Internal Target <span class="text-red-500">*</span></label>
                <input v-model="formService.target_internal_ip" type="text" placeholder="10.0.1.15"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white font-mono focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              </div>
              <div>
                <label class="block text-xs font-bold text-slate-700 dark:text-slate-300 mb-1.5">Port <span class="text-red-500">*</span></label>
                <input v-model.number="formService.target_port" type="number" min="1" max="65535" placeholder="8080"
                  class="w-full px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-sm text-slate-900 dark:text-white font-mono focus:outline-none focus:ring-2 focus:ring-primary/50 focus:border-primary transition-all placeholder:text-slate-400" />
              </div>
            </div>
          </div>

          <div class="flex gap-3 px-6 py-4 bg-slate-50 dark:bg-slate-800/50 border-t border-slate-100 dark:border-slate-800">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">
              Batal
            </button>
            <button @click="exposeService"
              :disabled="isSubmitting || !formService.tunnel_id || !formService.subdomain || !formService.target_internal_ip"
              class="flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-bold transition-all">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>rocket_launch</span>
              {{ isSubmitting ? 'Exposing...' : 'Expose Sekarang' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

    <!-- ── Modal: Confirm Destructive Action ─── -->
    <Transition name="slide-up">
      <div v-if="activeModal === 'delete-confirm' || activeModal === 'revoke-confirm'"
        class="fixed inset-0 z-50 flex items-center justify-center p-4 pointer-events-none">
        <div @click.stop class="pointer-events-auto w-full max-w-md bg-white dark:bg-slate-900 rounded-2xl shadow-2xl border border-slate-200 dark:border-slate-800 overflow-hidden">
          <div class="px-6 py-8 flex flex-col items-center text-center">
            <div :class="['w-14 h-14 rounded-2xl flex items-center justify-center mb-4',
              confirmTarget?.type === 'delete-tunnel' ? 'bg-red-100 dark:bg-red-900/30' : 'bg-amber-100 dark:bg-amber-900/30']">
              <span :class="['material-symbols-outlined text-2xl',
                confirmTarget?.type === 'delete-tunnel' ? 'text-red-600 dark:text-red-400' : 'text-amber-600 dark:text-amber-400']">
                {{ confirmTarget?.type === 'delete-tunnel' ? 'delete_forever' : 'block' }}
              </span>
            </div>
            <h3 class="font-black text-slate-900 dark:text-white text-base mb-2">
              {{ confirmTarget?.type === 'delete-tunnel' ? 'Hapus Tunnel?' : 'Cabut Akses?' }}
            </h3>
            <p class="text-sm text-slate-500 dark:text-slate-400 leading-relaxed">
              <template v-if="confirmTarget?.type === 'delete-tunnel'">
                Tunnel <strong class="text-slate-700 dark:text-slate-300">"{{ confirmTarget.label }}"</strong> akan dihapus beserta semua permission dan subdomain terkait. Aksi ini <strong>tidak dapat dibatalkan</strong>.
              </template>
              <template v-else-if="confirmTarget?.type === 'revoke-permission'">
                Akses tunnel untuk <strong class="text-slate-700 dark:text-slate-300">{{ confirmTarget.label }}</strong> akan dicabut. User tidak bisa membuat subdomain baru.
              </template>
              <template v-else>
                Layanan <strong class="text-slate-700 dark:text-slate-300">"{{ confirmTarget?.label }}"</strong> akan dicabut dari Cloudflare dan tidak lagi dapat diakses publik.
              </template>
            </p>
          </div>
          <div class="flex gap-3 px-6 pb-6">
            <button @click="closeModal" class="flex-1 px-4 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 text-sm font-bold text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-700 transition-all">
              Batal
            </button>
            <button @click="confirmDelete" :disabled="isSubmitting"
              :class="['flex-1 flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl text-white text-sm font-bold transition-all disabled:opacity-50',
                confirmTarget?.type === 'delete-tunnel' ? 'bg-red-600 hover:bg-red-700' : 'bg-amber-500 hover:bg-amber-600']">
              <span v-if="isSubmitting" class="w-4 h-4 border-2 border-white/30 border-t-white rounded-full animate-spin"></span>
              <span class="select-none material-symbols-outlined text-sm" v-else>{{ confirmTarget?.type === 'delete-tunnel' ? 'delete' : 'block' }}</span>
              {{ isSubmitting ? 'Memproses...' : confirmTarget?.type === 'delete-tunnel' ? 'Ya, Hapus' : 'Ya, Cabut' }}
            </button>
          </div>
        </div>
      </div>
    </Transition>

  </div>
</template>

<style scoped>
/* Toast transition */
.toast-enter-active, .toast-leave-active { transition: all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1); }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateY(-12px) scale(0.95); }

/* Modal backdrop fade */
.fade-enter-active, .fade-leave-active { transition: opacity 0.2s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

/* Modal slide-up */
.slide-up-enter-active { transition: all 0.25s cubic-bezier(0.34, 1.56, 0.64, 1); }
.slide-up-leave-active { transition: all 0.15s ease-in; }
.slide-up-enter-from { opacity: 0; transform: translateY(16px) scale(0.98); }
.slide-up-leave-to { opacity: 0; transform: translateY(8px) scale(0.98); }
</style>