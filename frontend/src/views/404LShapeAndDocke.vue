<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { RouterLink } from 'vue-router'

const isMenuOpen = ref(false)
const isDark = ref(false)

const menuItems = [
  { id: 'theme', name: 'Switch Theme', icon: 'light_mode', color: 'bg-yellow-400 text-slate-900 shadow-yellow-500/40' },
  { id: 'vm', name: 'Quick VM', icon: 'computer' },
  { id: 'lxc', name: 'Quick LXC', icon: 'box' },
  { id: 'tunnel', name: 'New Tunnel', icon: 'add_link' },
  { id: 'user', name: 'Invite User', icon: 'person_add' },
  { id: 'shell', name: 'Node Shell', icon: 'terminal' },
  { id: 'logs', name: 'Audit Logs', icon: 'history_edu' },
  { id: 'vault', name: 'Vault Access', icon: 'enhanced_encryption' },
  { id: 'assets', name: 'Assets', icon: 'inventory_2' },
  { id: 'provision', name: 'Provisioning', icon: 'settings_input_component' },
  { id: 'network', name: 'Network', icon: 'lan' },
  { id: 'settings', name: 'Settings', icon: 'settings' },
  { id: 'monitor', name: 'Monitoring', icon: 'analytics' },
  { id: 'power', name: 'Schedule', icon: 'schedule' },
  { id: 'support', name: 'Support', icon: 'help' },
]

// Membagi menu menjadi dua bilah secara selang-seling
const verticalItems = computed(() => menuItems.filter((_, i) => i % 2 === 0))   // 8 item
const horizontalItems = computed(() => menuItems.filter((_, i) => i % 2 !== 0)) // 7 item

const applyTheme = (dark: boolean) => {
  isDark.value = dark
  document.documentElement.classList.toggle('dark', dark)
  localStorage.setItem('theme', dark ? 'dark' : 'light')
}

const toggleTheme = () => applyTheme(!isDark.value)
const toggleMenu = () => isMenuOpen.value = !isMenuOpen.value

onMounted(() => {
  const saved = localStorage.getItem('theme')
  applyTheme(saved ? saved === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches)
})
</script>

<template>
  <div class="min-h-screen bg-slate-50 dark:bg-slate-950 flex items-center justify-center p-6 overflow-hidden relative transition-colors duration-500">
    
    <div class="absolute top-1/4 -left-20 w-96 h-96 bg-primary/20 rounded-full blur-[120px] animate-pulse"></div>
    <div class="absolute bottom-1/4 -right-20 w-80 h-80 bg-blue-600/10 rounded-full blur-[100px]"></div>

    <div class="max-w-md w-full text-center relative z-10 transition-all duration-500" :class="{'blur-sm scale-95 opacity-50': isMenuOpen}">
      <div class="relative inline-block mb-8">
        <span class="select-none material-symbols-outlined text-[120px] text-slate-200 dark:text-slate-800">router</span>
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

    <div class="fixed bottom-8 right-8 z-[100]">
      <div class="relative flex items-end justify-end">
        
        <div 
          class="absolute bottom-[calc(100%+0.5rem)] right-0 w-16 bg-white/70 dark:bg-slate-900/70 backdrop-blur-2xl border border-slate-200 dark:border-slate-700 rounded-full flex flex-col-reverse items-center justify-start py-2 gap-1 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)] origin-bottom shadow-2xl overflow-y-auto hide-scrollbar"
          :class="isMenuOpen ? 'max-h-[60vh] md:max-h-[450px] opacity-100' : 'max-h-0 opacity-0 border-transparent'"
        >
          <button 
            v-for="(item, index) in verticalItems" 
            :key="item.id"
            @click="item.id === 'theme' ? toggleTheme() : null"
            class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-x-2 hover:scale-125 hover:my-1 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10 hover:z-50"
            :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
          >
            <span class="select-none material-symbols-outlined text-[22px]">
              {{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}
            </span>
            <span class="absolute right-[calc(100%+14px)] px-3 py-1.5 bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-[10px] font-black uppercase tracking-widest rounded-md opacity-0 group-hover:opacity-100 transition-all duration-300 whitespace-nowrap shadow-xl pointer-events-none">
              {{ item.name }}
            </span>
          </button>
        </div>

        <div 
          class="absolute right-[calc(100%+0.5rem)] bottom-0 h-16 bg-white/70 dark:bg-slate-900/70 backdrop-blur-2xl border border-slate-200 dark:border-slate-700 rounded-full flex flex-row-reverse items-center justify-start px-2 gap-1 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)] origin-right shadow-2xl overflow-x-auto hide-scrollbar"
          :class="isMenuOpen ? 'max-w-[70vw] md:max-w-[400px] opacity-100' : 'max-w-0 opacity-0 border-transparent'"
        >
          <button 
            v-for="(item, index) in horizontalItems" 
            :key="item.id"
            @click="item.id === 'theme' ? toggleTheme() : null"
            class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-y-2 hover:scale-125 hover:mx-1 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10 hover:z-50"
            :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
          >
            <span class="select-none material-symbols-outlined text-[22px]">
              {{ item.icon }}
            </span>
            <span class="absolute bottom-[calc(100%+14px)] px-3 py-1.5 bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-[10px] font-black uppercase tracking-widest rounded-md opacity-0 group-hover:opacity-100 transition-all duration-300 whitespace-nowrap shadow-xl pointer-events-none">
              {{ item.name }}
            </span>
          </button>
        </div>

        <button 
          @click="toggleMenu" 
          class="w-16 h-16 rounded-full flex items-center justify-center transition-all duration-500 z-[150] shadow-2xl active:scale-90"
          :class="isMenuOpen ? 'bg-red-600 rotate-[225deg]' : 'bg-primary hover:bg-blue-600'"
        >
          <span class="select-none material-symbols-outlined text-4xl text-white">
            {{ isMenuOpen ? 'add' : 'bolt' }}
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

/* Utilitas untuk menyembunyikan scrollbar di Dock agar rapi */
.hide-scrollbar {
  -ms-overflow-style: none;  /* IE and Edge */
  scrollbar-width: none;  /* Firefox */
}
.hide-scrollbar::-webkit-scrollbar {
  display: none; /* Chrome, Safari and Opera */
}
</style>