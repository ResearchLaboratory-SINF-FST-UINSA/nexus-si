<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'

interface AuditLog {
  id: string
  actor_id: string | null
  action: string
  target_type: string
  target_id: string | null
  detail: string
  ip_address: string | null
  created_at: string
}

const logs = ref<AuditLog[]>([])
const isLoading = ref(true)
const searchQuery = ref('')

const fetchLogs = async () => {
  isLoading.value = true
  const token = localStorage.getItem('auth_token')
  try {
    const res = await fetch("https://api-nexus.61262.online/api/v1/audit?page_size=100", {
      headers: { 'Authorization': `Bearer ${token}` }
    })
    const data = await res.json()
    logs.value = data.items
  } catch (e) {
    console.error("Gagal mengambil log:", e)
  } finally {
    isLoading.value = false
  }
}

// Formatter untuk mempercantik tampilan Aksi (Action)
const formatAction = (action: string) => {
  return action.replace(/_/g, ' ')
}

// Warna Badge berdasarkan tipe aksi
const getActionClass = (action: string) => {
  if (action.includes('DELETE') || action.includes('REVOKE')) return 'bg-red-100 text-red-700 dark:bg-red-900/30 dark:text-red-400'
  if (action.includes('CREATE') || action.includes('GRANT')) return 'bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-400'
  if (action.includes('UPDATE')) return 'bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-400'
  return 'bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-400'
}

onMounted(fetchLogs)
</script>

<template>
  <div class="p-6">
    <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-6 mb-8">
      <div>
        <div class="flex items-center gap-3 mb-1">
          <div class="w-9 h-9 rounded-xl bg-primary/10 dark:bg-blue-900/40 flex items-center justify-center">
            <span class="select-none material-symbols-outlined text-primary text-lg">history_edu</span>
          </div>
          <h2 class="text-2xl font-black tracking-tight text-slate-900 dark:text-white uppercase">System Audit Logs</h2>
        </div>
        <p class="text-slate-500 dark:text-slate-400 text-sm ml-12 max-w-xxl">
          Rekam jejak seluruh aktivitas krusial sistem untuk transparansi keamanan dan akuntabilitas admin.
        </p>
      </div>

      <div class="flex items-center gap-2">
        <button @click="fetchLogs" class="p-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl hover:bg-slate-50 transition-all">
          <span class="select-none material-symbols-outlined text-slate-500 block">refresh</span>
        </button>
      </div>
    </div>

    <div class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-sm">
      <div class="overflow-x-auto">
        <table class="w-full text-left border-collapse">
          <thead>
            <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800 text-[11px] font-bold uppercase text-slate-500">
              <th class="p-4">Timestamp</th>
              <th class="p-4">Action</th>
              <th class="p-4">Target</th>
              <th class="p-4">Detail</th>
              <th class="p-4">IP Address</th>
            </tr>
          </thead>
          <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="log in logs" :key="log.id" class="hover:bg-slate-50/50 dark:hover:bg-slate-800/30 transition-colors text-xs">
              <td class="p-4 text-slate-500 whitespace-nowrap">
                {{ new Date(log.created_at).toLocaleString('id-ID') }}
              </td>
              <td class="p-4">
                <span :class="getActionClass(log.action)" class="px-2 py-1 rounded font-black uppercase text-[10px]">
                  {{ formatAction(log.action) }}
                </span>
              </td>
              <td class="p-4">
                <div class="flex flex-col">
                  <span class="font-bold text-slate-700 dark:text-slate-300">{{ log.target_type }}</span>
                  <span class="text-[10px] text-slate-400 font-mono truncate w-32">{{ log.target_id }}</span>
                </div>
              </td>
              <td class="p-4 text-slate-600 dark:text-slate-400 italic">
                "{{ log.detail }}"
              </td>
              <td class="p-4 font-mono text-slate-400">
                {{ log.ip_address || '0.0.0.0' }}
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-if="isLoading" class="p-10 text-center text-slate-400">Memuat riwayat sistem...</div>
    </div>
  </div>
</template>