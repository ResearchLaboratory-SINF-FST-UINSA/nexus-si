<script setup lang="ts">
import { ref, onMounted } from 'vue'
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

    <div class="fixed bottom-8 right-8 z-[100] flex items-center justify-end">
      
      <div 
        class="flex items-center justify-end rounded-full transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)] relative"
        :class="isMenuOpen ? 'w-[calc(100vw-4rem)] md:w-[700px] bg-white/70 dark:bg-slate-900/70 backdrop-blur-xl border border-slate-200 dark:border-slate-700 shadow-2xl h-16 pr-16' : 'w-16 bg-transparent border-transparent h-16 pr-0'"
      >
        
        <div 
          class="flex items-center gap-1 overflow-x-auto hide-scrollbar h-full w-full pl-4 transition-all duration-300"
          :class="isMenuOpen ? 'opacity-100' : 'opacity-0 pointer-events-none'"
        >
          <button 
            v-for="(item, index) in menuItems" 
            :key="item.id"
            @click="item.id === 'theme' ? toggleTheme() : null"
            class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-y-2 hover:scale-125 hover:mx-2 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10 hover:z-50"
            :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
            :style="{ transitionDelay: isMenuOpen ? `${index * 15}ms` : '0ms' }"
          >
            <span class="select-none material-symbols-outlined text-[22px]">
              {{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}
            </span>
            
            <span class="absolute -top-10 px-3 py-1.5 bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-[10px] font-black uppercase tracking-widest rounded-md opacity-0 group-hover:opacity-100 transition-all duration-300 whitespace-nowrap shadow-xl pointer-events-none">
              {{ item.name }}
            </span>
          </button>
        </div>

        <button 
          @click="toggleMenu" 
          class="absolute right-0 w-16 h-16 rounded-full flex items-center justify-center transition-all duration-500 z-[150] active:scale-90 shadow-2xl"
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