<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'

interface User {
  id: string;
  github_username: string;
  display_name: string | null;
  avatar_url: string | null;
  role: 'admin' | 'user';
  is_active: boolean;
  created_at: string;
  last_login: string | null; 
  updated_at: string;
}

const formatDate = (dateString: string | null) => {
  if (!dateString) return 'Never'
  
  return new Intl.DateTimeFormat('id-ID', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit'
  }).format(new Date(dateString))
}

// 2. Beritahu ref kalau dia akan berisi array dari User
// Tambahkan <User[]> setelah ref
const searchQuery = ref('')
const users = ref<User[]>([]) 
const isLoading = ref(true)

// --- Logic: Pencarian ---
const filteredUsers = computed(() => {
  if (!searchQuery.value) return users.value
  
  const q = searchQuery.value.toLowerCase()
  return users.value.filter(user => 
    user.github_username.toLowerCase().includes(q) || 
    (user.display_name && user.display_name.toLowerCase().includes(q)) ||
    user.id.toLowerCase().includes(q)
  )
})

const fetchUsers = async () => {
  isLoading.value = true
  const token = localStorage.getItem('auth_token')
  try {
    const res = await fetch("https://api-nexus.61262.online/api/v1/users", {
      headers: { 'Authorization': `Bearer ${token}` }
    })
    users.value = await res.json()
  } catch (e) { console.error(e) }
  finally { isLoading.value = false }
}

const changeRole = async (userId: string, newRole: string) => {
  const token = localStorage.getItem('auth_token')
  await fetch(`https://api-nexus.61262.online/api/v1/users/${userId}/role`, {
    method: 'PATCH',
    headers: { 
      'Authorization': `Bearer ${token}`,
      'Content-Type': 'application/json' // Tambahkan ini
    },
    body: JSON.stringify({ role: newRole }) // Kirim sebagai Body JSON
  })
  fetchUsers()
}

const toggleStatus = async (userId: string) => {
  const token = localStorage.getItem('auth_token')
  await fetch(`https://api-nexus.61262.online/api/v1/users/${userId}`, {
    method: 'DELETE',
    headers: { 'Authorization': `Bearer ${token}` }
  })
  fetchUsers()
}

onMounted(fetchUsers)
</script>

<template>
  <div class="p-6">
    <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-6 mb-8">
      <div>
        <div class="flex items-center gap-3 mb-1">
          <div class="w-9 h-9 rounded-xl bg-primary/10 dark:bg-blue-900/40 flex items-center justify-center">
            <span class="select-none material-symbols-outlined text-primary text-lg">manage_accounts</span>
          </div>
          <h2 class="text-2xl font-black tracking-tight text-slate-900 dark:text-white uppercase">
            User Management
          </h2>
        </div>
        <p class="text-slate-500 dark:text-slate-400 text-sm ml-12 max-w-xxl">
          Kelola akses pengguna, atur role administrator, dan pantau status aktif serta aktivitas login terakhir secara real-time.
        </p>
      </div>

      <div class="flex items-center gap-2 w-full sm:w-auto">
        <div class="relative w-full sm:w-64">
          <span class="select-none material-symbols-outlined absolute left-3 top-2.5 text-slate-400 text-sm">search</span>
          <input 
            v-model="searchQuery"
            type="text" 
            placeholder="Cari user atau UUID..."
            class="w-full pl-9 pr-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-sm focus:outline-none focus:ring-2 focus:ring-primary/50 transition-all shadow-sm"
          />
        </div>

        <button 
          @click="fetchUsers" 
          class="p-2.5 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 hover:bg-slate-50 dark:hover:bg-slate-800 rounded-xl transition-colors shadow-sm shrink-0 flex items-center justify-center"
          title="Reload Data"
        >
          <span class="select-none material-symbols-outlined text-slate-500 text-[20px]">refresh</span>
        </button>
      </div>
    </div>

    <div class="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-sm">
      <table class="w-full text-left border-collapse">
        <thead>
        <tr class="bg-slate-50 dark:bg-slate-800/50 border-b border-slate-200 dark:border-slate-800">
            <th class="p-4 text-xs font-bold uppercase text-slate-500">User</th>
            <th class="p-4 text-xs font-bold uppercase text-slate-500">Role</th>
            <th class="p-4 text-xs font-bold uppercase text-slate-500">Last Login</th>
            <th class="p-4 text-xs font-bold uppercase text-slate-500">Updated</th>
            <th class="p-4 text-xs font-bold uppercase text-slate-500">Status</th>
            <th class="p-4 text-xs font-bold uppercase text-slate-500 text-right">Actions</th>
        </tr>
        </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-slate-800">
            <tr v-for="user in filteredUsers" :key="user.id" class="hover:bg-slate-50/50 dark:hover:bg-slate-800/30 transition-colors">
                <td class="p-4">
                <div class="flex items-center gap-3">
                    <img 
                    :src="user.avatar_url || 'https://api.dicebear.com/7.x/avataaars/svg?seed=' + user.github_username" 
                    class="w-8 h-8 rounded-full border border-slate-200" 
                    />
                    <div>
                    <p class="text-sm font-bold text-slate-900 dark:text-white">{{ user.display_name || user.github_username }}</p>
                    <p class="text-[10px] text-slate-500 lowercase">{{ user.github_username }}</p>
                    </div>
                </div>
                </td>

                <td class="p-4">
                <span :class="user.role === 'admin' ? 'bg-purple-100 text-purple-700 dark:bg-purple-900/30 dark:text-purple-400' : 'bg-blue-100 text-blue-700 dark:bg-blue-900/30 dark:text-blue-400'" 
                    class="px-2 py-1 rounded text-[10px] font-black uppercase">
                    {{ user.role }}
                </span>
                </td>

                <td class="p-4 text-[11px] text-slate-600 dark:text-slate-400 font-medium">
                {{ formatDate(user.last_login) }}
                </td>

                <td class="p-4 text-[11px] text-slate-600 dark:text-slate-400 font-medium">
                {{ formatDate(user.updated_at) }}
                </td>

                <td class="p-4">
                <div class="flex items-center gap-1.5">
                    <div :class="user.is_active ? 'bg-emerald-500' : 'bg-red-500'" class="w-1.5 h-1.5 rounded-full"></div>
                    <span class="text-xs font-medium text-slate-600 dark:text-slate-400">
                    {{ user.is_active ? 'Active' : 'Revoked' }}
                    </span>
                </div>
                </td>

                <td class="p-4 text-right">
                <div class="flex justify-end gap-2">
                    <button v-if="user.role !== 'admin'" @click="changeRole(user.id, 'admin')" 
                    class="text-[10px] font-bold text-purple-600 hover:underline uppercase">Grant Admin</button>
                    <button v-else @click="changeRole(user.id, 'user')" 
                    class="text-[10px] font-bold text-slate-400 hover:underline uppercase">Revoke Admin</button>

                    <button @click="toggleStatus(user.id)" 
                    :class="user.is_active ? 'text-red-600' : 'text-emerald-600'"
                    class="text-[10px] font-bold hover:underline uppercase">
                    {{ user.is_active ? 'Revoke Access' : 'Restore Access' }}
                    </button>
                </div>
                </td>
            </tr>
            </tbody>
      </table>
      
      <div v-if="isLoading" class="p-10 text-center text-slate-400 text-sm">Loading users data...</div>
      <div v-if="!isLoading && users.length === 0" class="p-10 text-center text-slate-400 text-sm">No users found.</div>
    </div>
  </div>
</template>