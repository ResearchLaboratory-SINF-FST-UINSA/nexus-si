<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

const isMenuOpen = ref(false)
const isDark = ref(false)

// Kategori aktif. Jika null, berarti sedang menampilkan kategori utama.
const activeCategory = ref<string | null>(null)

// 1. Definisikan 4 Kategori Utama
const categories = [
  { id: 'compute', name: 'Compute & Node', icon: 'dns', color: 'bg-indigo-500 text-white border-indigo-600 shadow-indigo-500/40' },
  { id: 'network', name: 'Network & Assets', icon: 'lan', color: 'bg-blue-500 text-white border-blue-600 shadow-blue-500/40' },
  { id: 'security', name: 'Security & Logs', icon: 'shield', color: 'bg-emerald-500 text-white border-emerald-600 shadow-emerald-500/40' },
  { id: 'system', name: 'System & Config', icon: 'settings', color: 'bg-slate-700 text-white border-slate-800 shadow-slate-700/40' },
]

// 2. Kelompokkan 15 Menu ke dalam Kategori
const subMenus: Record<string, any[]> = {
  compute: [
    { id: 'vm', name: 'Quick VM', icon: 'computer' },
    { id: 'lxc', name: 'Quick LXC', icon: 'box' },
    { id: 'shell', name: 'Node Shell', icon: 'terminal' },
    { id: 'provision', name: 'Provisioning', icon: 'settings_input_component' }
  ],
  network: [
    { id: 'tunnel', name: 'New Tunnel', icon: 'add_link' },
    { id: 'network', name: 'Network', icon: 'lan' },
    { id: 'monitor', name: 'Monitoring', icon: 'analytics' },
    { id: 'assets', name: 'Assets', icon: 'inventory_2' }
  ],
  security: [
    { id: 'user', name: 'Invite User', icon: 'person_add' },
    { id: 'logs', name: 'Audit Logs', icon: 'history_edu' },
    { id: 'vault', name: 'Vault Access', icon: 'enhanced_encryption' }
  ],
  system: [
    { id: 'theme', name: 'Switch Theme', icon: 'light_mode', color: 'bg-yellow-400 text-slate-900 border-yellow-500 shadow-yellow-500/40' },
    { id: 'settings', name: 'Settings', icon: 'settings' },
    { id: 'power', name: 'Schedule', icon: 'schedule' },
    { id: 'support', name: 'Support', icon: 'help' }
  ]
}

const applyTheme = (dark: boolean) => {
  isDark.value = dark
  document.documentElement.classList.toggle('dark', dark)
  localStorage.setItem('theme', dark ? 'dark' : 'light')
}

const toggleTheme = () => applyTheme(!isDark.value)

// --- 🧭 LOGIKA NAVIGASI MENU ---
const handleMainFabClick = () => {
  if (!isMenuOpen.value) {
    // Buka menu, tampilkan kategori
    isMenuOpen.value = true
    activeCategory.value = null
  } else {
    if (activeCategory.value !== null) {
      // Jika sedang di dalam sub-menu, tombol utama berfungsi sebagai "Back"
      activeCategory.value = null
    } else {
      // Jika di layar kategori, tutup menu sepenuhnya
      isMenuOpen.value = false
    }
  }
}

const selectCategory = (catId: string) => {
  activeCategory.value = catId
}

const handleAction = (id: string) => {
  if (id === 'theme') toggleTheme()
  
  // Opsional: Tutup menu setelah aksi dipilih
  isMenuOpen.value = false
  activeCategory.value = null
}

// --- 📐 LOGIKA BUSUR TUNGGAL (SINGLE ARC) ---
// Karena item maksimal hanya 4, kita cukup pakai 1 lapis lengkungan yang rapi
const getCoords = (index: number, total: number, isActive: boolean) => {
  if (!isActive) return { x: 0, y: 0 } // Jika tidak aktif, sembunyikan di titik pusat (0,0)

  const radius = 120;     // Jarak radius seragam
  const startAngle = 270; // Sudut Atas
  const endAngle = 180;   // Sudut Kiri
  
  // Sebar merata antara atas dan kiri
  let angle = 225; // Default di tengah jika cuma 1 item
  if (total > 1) {
    angle = startAngle - (index * ((startAngle - endAngle) / (total - 1)));
  }

  const rad = (angle * Math.PI) / 180;
  return { 
    x: Math.cos(rad) * radius, 
    y: Math.sin(rad) * radius 
  }
}

onMounted(() => {
  const saved = localStorage.getItem('theme')
  applyTheme(saved ? saved === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches)
})
</script>

<template>
  <div class="min-h-screen bg-slate-50 dark:bg-slate-950 flex items-center justify-center p-6 overflow-hidden relative transition-colors duration-500">
    
    <div class="absolute top-1/4 -left-20 w-96 h-96 bg-primary/20 rounded-full blur-[120px] animate-pulse"></div>
    <div class="absolute bottom-1/4 -right-20 w-80 h-80 bg-blue-600/10 rounded-full blur-[100px]"></div>

    <div class="max-w-md w-full text-center relative z-10 transition-all duration-500" :class="{'blur-md scale-95 opacity-20': isMenuOpen}">
      <div class="relative inline-block mb-8">
        <span class="select-none material-symbols-outlined text-[120px] text-slate-200 dark:text-slate-800 ">router</span>
        <div class="absolute inset-0 flex items-center justify-center">
          <span class="select-none material-symbols-outlined text-4xl text-primary animate-bounce">question_mark</span>
        </div>
      </div>

      <h1 class="text-7xl font-black text-slate-900 dark:text-white tracking-tighter mb-4">404</h1>
      <h2 class="text-xl font-bold text-slate-800 dark:text-slate-200 mb-4 uppercase tracking-widest">Route Not Found</h2>
      
      <p class="text-slate-500 dark:text-slate-400 font-medium mb-10 leading-relaxed">
        Sepertinya paket data kamu tersesat di hop yang salah. Halaman yang kamu cari tidak ada di infrastruktur Nexus-SI.
      </p>

      <div class="flex flex-col sm:flex-row gap-4 justify-center">
        <RouterLink to="/" class="btn-primary">
          <span class="select-none material-symbols-outlined text-xl transition-transform">west</span>
          Kembali ke Dashboard
        </RouterLink>
        <a href="https://github.com/ResearchLaboratory-SINF-FST-UINSA/nexus-si" target="_blank" class="btn-secondary">
          Laporkan Bug
        </a>
      </div>

      <div class="mt-16 pt-8 border-t border-slate-200 dark:border-slate-900 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">
        FST UIN Sunan Ampel Surabaya • System Information
      </div>
    </div>

    <div class="fixed bottom-12 right-12 z-[100]">
      <div class="relative flex items-center justify-center">
        
        <button 
          v-for="(cat, index) in categories" 
          :key="cat.id"
          @click="selectCategory(cat.id)"
          class="absolute w-14 h-14 rounded-full shadow-xl flex items-center justify-center border group hover:z-[120] hover:scale-110 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)]"
          :class="[
            cat.color,
            isMenuOpen && activeCategory === null ? 'opacity-100' : 'opacity-0 scale-50 pointer-events-none'
          ]"
          :style="{
            transform: `translate(${getCoords(index, categories.length, isMenuOpen && activeCategory === null).x}px, ${getCoords(index, categories.length, isMenuOpen && activeCategory === null).y}px) rotate(${isMenuOpen && activeCategory === null ? 0 : -90}deg)`,
            transitionDelay: isMenuOpen && activeCategory === null ? `${index * 40}ms` : '0ms'
          }"
        >
          <span class="select-none material-symbols-outlined text-2xl">{{ cat.icon }}</span>
          <span class="fab-label">{{ cat.name }}</span>
        </button>

        <template v-for="(group, catId) in subMenus" :key="catId">
          <button 
            v-for="(item, index) in group" 
            :key="item.id"
            @click="handleAction(item.id)"
            class="absolute w-12 h-12 rounded-full shadow-xl flex items-center justify-center border group hover:z-[120] hover:scale-110 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)]"
            :class="[
              item.color ? item.color : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-primary',
              isMenuOpen && activeCategory === catId ? 'opacity-100' : 'opacity-0 scale-50 pointer-events-none'
            ]"
            :style="{
              transform: `translate(${getCoords(index, group.length, isMenuOpen && activeCategory === catId).x}px, ${getCoords(index, group.length, isMenuOpen && activeCategory === catId).y}px) rotate(${isMenuOpen && activeCategory === catId ? 0 : 90}deg)`,
              transitionDelay: isMenuOpen && activeCategory === catId ? `${index * 40}ms` : '0ms'
            }"
          >
            <span class="select-none material-symbols-outlined text-xl">
              {{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}
            </span>
            <span class="fab-label">{{ item.name }}</span>
          </button>
        </template>

        <button 
          @click="handleMainFabClick" 
          class="w-16 h-16 rounded-full flex items-center justify-center transition-all duration-500 z-[150] shadow-2xl active:scale-90"
          :class="{
            'bg-primary hover:bg-blue-600': !isMenuOpen,
            'bg-red-600 rotate-[225deg]': isMenuOpen && activeCategory === null,
            'bg-slate-700 dark:bg-slate-600': isMenuOpen && activeCategory !== null
          }"
        >
          <span class="select-none material-symbols-outlined text-3xl text-white transition-transform duration-300">
            {{ !isMenuOpen ? 'bolt' : (activeCategory === null ? 'add' : 'arrow_back') }}
          </span>
        </button>

      </div>
    </div>
  </div>
</template>

<style scoped>
.material-symbols-outlined {
  font-variation-settings: 'FILL' 0, 'wght' 600, 'GRAD' 0, 'opsz' 24;
}

.btn-primary {
  @apply px-8 py-4 bg-primary hover:bg-blue-600 text-white rounded-2xl font-black text-sm shadow-xl shadow-primary/25 flex items-center justify-center gap-2 active:scale-95 transition-all;
}

.btn-secondary {
  @apply px-8 py-4 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-800 rounded-2xl font-black text-sm hover:bg-slate-50 dark:hover:bg-slate-800 transition-all flex items-center justify-center gap-2 active:scale-95;
}

/* Tooltip Label */
.fab-label {
  @apply absolute right-[calc(100%+14px)] px-3 py-1.5 bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-[10px] font-black uppercase tracking-widest rounded-lg opacity-0 group-hover:opacity-100 transition-all duration-300 whitespace-nowrap shadow-2xl pointer-events-none z-[130];
}

button {
  will-change: transform, opacity, background-color;
}
</style>