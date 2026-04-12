<script setup lang="ts">
import { ref, computed } from 'vue'

// --- State ---
const isLoading = ref(false)
const activeMethod = ref('linked_clone')

const form = ref({
  hostname: '',
  node: 'pve-01',
  cpu: 2,
  ram: 2048,
  disk: 20,
  source_id: null,
  os_template: '',
  cloud_user: 'ubuntu',
  ssh_key: '',
  iac_code: '{}'
})

// --- Options Data (Idealnya dari API Metadata) ---
const methods = [
  { id: 'iso', name: 'ISO Install', icon: 'album', desc: 'Instal manual dari file ISO' },
  { id: 'full_clone', name: 'Full Clone', icon: 'content_copy', desc: 'Salin total dari VM yang ada' },
  { id: 'linked_clone', name: 'Linked Clone', icon: 'link', desc: 'Hemat storage, butuh Master' },
  { id: 'template', name: 'From Template', icon: 'temp_preferences_custom', desc: 'Gunakan Gold Image' },
  { id: 'lxc_template', name: 'LXC Container', icon: 'box', desc: 'Ringan, berbasis sistem kontainer' },
  { id: 'cloud_init', name: 'Cloud-Init', icon: 'auto_awesome', desc: 'Automated OS Setup' },
  { id: 'terraform', name: 'Terraform', icon: 'terminal', desc: 'Infrastructure as Code' },
  { id: 'opentofu', name: 'OpenTofu', icon: 'code_blocks', desc: 'Open Source IaC' },
]

const nodes = ['pve-01', 'pve-02', 'node-worker-01']

// --- Logic ---
const submitProvision = async () => {
  isLoading.value = true
  try {
    // Simulasi API Call ke POST /api/v1/infrastructure/provision
    console.log("Sending Payload:", { method: activeMethod.value, ...form.value })
    // await api.post('/infrastructure/provision', { method: activeMethod.value, ...form.value })
    alert('Provisioning started successfully!')
  } finally {
    isLoading.value = false
  }
}
</script>

<template>
  <div class="p6 space-y-8">
    <div class="flex flex-col gap-1">
      <h2 class="text-2xl font-black text-slate-900 dark:text-white tracking-tight">Provisioning Center</h2>
      <p class="text-sm text-slate-500 dark:text-slate-400 font-medium">Siapkan infrastruktur baru dalam hitungan detik.</p>
    </div>

    <div class="grid grid-cols-1 lg:grid-cols-3 gap-8">
      
      <div class="lg:col-span-1 space-y-4">
        <h3 class="text-xs font-black text-primary uppercase tracking-widest px-2">Pilih Metode</h3>
        <div class="grid grid-cols-1 gap-2">
          <button 
            v-for="m in methods" :key="m.id"
            @click="activeMethod = m.id"
            :class="[
              'flex items-start gap-4 p-4 rounded-2xl border transition-all text-left group',
              activeMethod === m.id 
                ? 'bg-primary border-primary text-white shadow-xl shadow-primary/20' 
                : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-800 hover:border-primary/50'
            ]"
          >
            <span class="select-none material-symbols-outlined mt-1" :class="activeMethod === m.id ? 'text-white' : 'text-primary'">
              {{ m.icon }}
            </span>
            <div>
              <p class="text-sm font-black tracking-tight">{{ m.name }}</p>
              <p class="text-[10px] font-bold opacity-70 leading-tight" :class="activeMethod === m.id ? 'text-blue-100' : 'text-slate-500'">
                {{ m.desc }}
              </p>
            </div>
          </button>
        </div>
      </div>

      <div class="lg:col-span-2">
        <div class="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
          <div class="p-8 space-y-6">
            
            <div class="grid grid-cols-2 gap-6">
              <div class="col-span-2 sm:col-span-1 space-y-2">
                <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">Hostname</label>
                <input v-model="form.hostname" type="text" placeholder="misal: web-server-prod" 
                  class="w-full px-4 py-3 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-bold focus:ring-2 focus:ring-primary/20 outline-none transition-all dark:text-white" />
              </div>
              <div class="col-span-2 sm:col-span-1 space-y-2">
                <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">Target Node</label>
                <select v-model="form.node" class="w-full px-4 py-3 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-bold outline-none dark:text-white">
                  <option v-for="n in nodes" :key="n" :value="n">{{ n }}</option>
                </select>
              </div>
            </div>

            <hr class="border-slate-100 dark:border-slate-800" />

            <div class="space-y-6">
              <h3 class="text-xs font-black text-primary uppercase tracking-widest">Konfigurasi Spesifik: {{ activeMethod.replace('_', ' ') }}</h3>
              
              <div v-if="['full_clone', 'linked_clone', 'template'].includes(activeMethod)" class="space-y-2">
                <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">Source VMID</label>
                <input v-model.number="form.source_id" type="number" placeholder="ID VM Master (misal: 101)" 
                  class="w-full px-4 py-3 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-bold outline-none dark:text-white" />
              </div>

              <div v-if="['iso', 'lxc_template'].includes(activeMethod)" class="space-y-2">
                <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">Storage & Template</label>
                <input v-model="form.os_template" type="text" :placeholder="activeMethod === 'iso' ? 'Nama File ISO' : 'Template:ubuntu-24.04'" 
                  class="w-full px-4 py-3 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-bold outline-none dark:text-white" />
              </div>

              <div v-if="activeMethod === 'cloud_init'" class="grid grid-cols-2 gap-4">
                <div class="col-span-1 space-y-2">
                  <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">Default User</label>
                  <input v-model="form.cloud_user" type="text" class="w-full px-4 py-3 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-bold dark:text-white" />
                </div>
                <div class="col-span-2 space-y-2">
                  <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">SSH Public Key</label>
                  <textarea v-model="form.ssh_key" rows="3" class="w-full px-4 py-3 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl text-xs font-mono dark:text-white"></textarea>
                </div>
              </div>

              <div v-if="['terraform', 'opentofu'].includes(activeMethod)" class="space-y-2">
                <div class="flex justify-between items-center">
                  <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">HCL Configuration / Variables</label>
                  <span class="text-[10px] bg-amber-500/10 text-amber-600 px-2 py-0.5 rounded font-black uppercase">Advanced</span>
                </div>
                <textarea v-model="form.iac_code" rows="8" class="w-full px-4 py-3 bg-slate-900 text-emerald-400 border border-slate-700 rounded-xl text-xs font-mono outline-none"></textarea>
              </div>

              <div v-if="!['terraform', 'opentofu'].includes(activeMethod)" class="grid grid-cols-3 gap-6">
                <div class="space-y-2">
                  <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">vCPU: {{ form.cpu }}</label>
                  <input type="range" min="1" max="16" v-model="form.cpu" class="w-full h-1.5 bg-slate-200 dark:bg-slate-700 rounded-lg appearance-none cursor-pointer accent-primary" />
                </div>
                <div class="space-y-2">
                  <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">RAM: {{ (form.ram / 1024).toFixed(1) }} GB</label>
                  <input type="range" min="512" max="16384" step="512" v-model="form.ram" class="w-full h-1.5 bg-slate-200 dark:bg-slate-700 rounded-lg appearance-none cursor-pointer accent-primary" />
                </div>
                <div class="space-y-2">
                  <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">DISK: {{ form.disk }} GB</label>
                  <input type="range" min="10" max="500" v-model="form.disk" class="w-full h-1.5 bg-slate-200 dark:bg-slate-700 rounded-lg appearance-none cursor-pointer accent-primary" />
                </div>
              </div>
            </div>
          </div>

          <div class="px-8 py-6 bg-slate-50 dark:bg-slate-800/30 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between">
            <div class="flex items-center gap-2 text-slate-400">
              <span class="select-none material-symbols-outlined text-sm">info</span>
              <p class="text-[10px] font-bold uppercase italic">Aksi ini akan dicatat dalam Audit Logs</p>
            </div>
            <button 
              @click="submitProvision"
              :disabled="isLoading || !form.hostname"
              class="flex items-center gap-2 px-8 py-3 bg-primary hover:bg-blue-600 disabled:opacity-50 text-white rounded-2xl font-black text-sm transition-all shadow-lg shadow-primary/25 active:scale-95"
            >
              <span class="select-none material-symbols-outlined text-xl">{{ isLoading ? 'sync' : 'rocket_launch' }}</span>
              {{ isLoading ? 'Processing...' : 'Deploy Resource' }}
            </button>
          </div>
        </div>
      </div>

    </div>
  </div>
</template>

<style scoped>
/* Transisi untuk perubahan field dinamis */
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }

/* Custom Range Input */
input[type="range"]::-webkit-slider-thumb {
  -webkit-appearance: none;
  appearance: none;
  width: 16px;
  height: 16px;
  background: #3b82f6;
  border-radius: 50%;
  cursor: pointer;
}
</style>



<!-- 
<script setup lang="ts">
import { ref, onMounted, watch } from 'vue'
import axios from 'axios' // Pastikan sudah install axios atau pakai fetch bawaan

// --- State Data dari Database ---
const nodes = ref([])        // Ambil dari AssetType.physical_node
const templates = ref([])    // Ambil dari daftar OS Template di DB
const sourceVMs = ref([])    // Ambil dari Asset untuk keperluan Cloning
const isLoading = ref(false)
const isFetching = ref(true)
const activeMethod = ref('linked_clone')

// --- Form State ---
const form = ref({
  hostname: '',
  node: '',
  cpu: 2,
  ram: 2048,
  disk: 20,
  source_id: null,
  os_template: '',
  cloud_user: 'ubuntu',
  ssh_key: '',
  iac_code: '{}',
  asset_type: 'virtual_machine' // Default
})

// --- 1. Fungsi Ambil Data dari Database (Metadata) ---
const fetchMetadata = async () => {
  isFetching.value = true
  const token = localStorage.getItem('auth_token')
  
  try {
    // Kita panggil 3 data sekaligus agar efisien
    const [resNodes, resTemplates, resAssets] = await Promise.all([
      axios.get('https://api-nexus.61262.online/api/v1/infrastructure/nodes', { headers: { Authorization: `Bearer ${token}` } }),
      axios.get('https://api-nexus.61262.online/api/v1/infrastructure/templates', { headers: { Authorization: `Bearer ${token}` } }),
      axios.get('https://api-nexus.61262.online/api/v1/assets', { headers: { Authorization: `Bearer ${token}` } })
    ])

    nodes.value = resNodes.data
    templates.value = resTemplates.data
    sourceVMs.value = resAssets.data.filter((a: any) => a.asset_type !== 'physical_node')
    
    // Set default node jika ada
    if (nodes.value.length > 0) form.value.node = nodes.value[0].hostname
  } catch (error) {
    console.error("Gagal mengambil metadata provisioning:", error)
  } finally {
    isFetching.value = false
  }
}

// --- 2. Fungsi Kirim Data ke API Provisioning ---
const submitProvision = async () => {
  isLoading.value = true
  const token = localStorage.getItem('auth_token')

  // Sesuaikan asset_type berdasarkan metode
  form.value.asset_type = activeMethod.value === 'lxc_template' ? 'lxc' : 'virtual_machine'

  try {
    const response = await axios.post(
      'https://api-nexus.61262.online/api/v1/infrastructure/provision',
      { 
        method: activeMethod.value, 
        ...form.value 
      },
      { headers: { Authorization: `Bearer ${token}` } }
    )

    if (response.status === 200 || response.status === 201) {
      alert(`Sukses! ${form.value.hostname} sedang disiapkan. Pantau statusnya di Dashboard.`)
      // Reset form atau arahkan ke dashboard
    }
  } catch (error: any) {
    const errorMsg = error.response?.data?.detail || "Terjadi kesalahan sistem"
    alert(`Gagal: ${errorMsg}`)
  } finally {
    isLoading.value = false
  }
}

onMounted(() => {
  fetchMetadata()
})

// Otomatis ganti label input jika metode berubah
watch(activeMethod, (newVal) => {
  if (newVal === 'lxc_template') form.value.asset_type = 'lxc'
  else form.value.asset_type = 'virtual_machine'
})
</script>

<template>
  <div class="max-w-6xl mx-auto space-y-8">
    <div v-if="isFetching" class="flex flex-col items-center justify-center py-20">
      <span class="select-none material-symbols-outlined animate-spin text-4xl text-primary">sync</span>
      <p class="text-xs font-black text-slate-400 mt-4 uppercase tracking-widest">Menghubungkan ke Proxmox Cluster...</p>
    </div>

    <div v-else class="grid grid-cols-1 lg:grid-cols-3 gap-8">
      <div class="lg:col-span-2">
        <div class="bg-white dark:bg-slate-900 rounded-3xl border border-slate-200 dark:border-slate-800 shadow-sm overflow-hidden">
          <div class="p-8 space-y-6">
            
            <div class="grid grid-cols-2 gap-6">
              <div class="col-span-2 sm:col-span-1 space-y-2">
                <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">Hostname</label>
                <input v-model="form.hostname" type="text" class="input-modern" placeholder="nexus-web-01" />
              </div>
              <div class="col-span-2 sm:col-span-1 space-y-2">
                <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">Target Node</label>
                <select v-model="form.node" class="select-modern">
                  <option v-for="n in nodes" :key="n.id" :value="n.hostname">{{ n.hostname }} ({{ n.status }})</option>
                </select>
              </div>
            </div>

            <hr class="border-slate-100 dark:border-slate-800" />

            <div v-if="['full_clone', 'linked_clone', 'template'].includes(activeMethod)" class="space-y-2">
              <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">Pilih Master VM/Template</label>
              <select v-model="form.source_id" class="select-modern">
                <option v-for="vm in sourceVMs" :key="vm.vmid" :value="vm.vmid">
                  ID {{ vm.vmid }} - {{ vm.hostname }}
                </option>
              </select>
            </div>

            <div v-if="['iso', 'lxc_template'].includes(activeMethod)" class="space-y-2">
              <label class="text-[11px] font-black text-slate-400 uppercase tracking-widest">OS Image / Template</label>
              <select v-model="form.os_template" class="select-modern">
                <option v-for="t in templates" :key="t" :value="t">{{ t }}</option>
              </select>
            </div>

            </div>

          <div class="px-8 py-6 bg-slate-50 dark:bg-slate-800/30 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between">
            <button 
              @click="submitProvision"
              :disabled="isLoading || !form.hostname || (['clone', 'template'].includes(activeMethod) && !form.source_id)"
              class="btn-primary-deploy"
            >
              <span class="select-none material-symbols-outlined text-xl">{{ isLoading ? 'sync' : 'rocket_launch' }}</span>
              {{ isLoading ? 'Deploying...' : 'Deploy Resource' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.input-modern {
  @apply w-full px-4 py-3 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-bold focus:ring-2 focus:ring-primary/20 outline-none transition-all dark:text-white;
}
.select-modern {
  @apply w-full px-4 py-3 bg-slate-50 dark:bg-slate-800/50 border border-slate-200 dark:border-slate-700 rounded-xl text-sm font-bold outline-none dark:text-white cursor-pointer;
}
.btn-primary-deploy {
  @apply flex items-center gap-2 px-8 py-3 bg-primary hover:bg-blue-600 disabled:opacity-50 text-white rounded-2xl font-black text-sm transition-all shadow-lg shadow-primary/25 active:scale-95;
}
</style> -->