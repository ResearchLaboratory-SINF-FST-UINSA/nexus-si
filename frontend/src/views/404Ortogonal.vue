<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

const isMenuOpen = ref(false)
const isDark = ref(false)

const menuItems = [
  { id: 'theme', name: 'Switch Theme', icon: 'light_mode', color: 'bg-yellow-400 text-slate-900 border-yellow-500 shadow-yellow-500/40' },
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

// --- 📐 LOGIKA L-SHAPE (ORTHOGONAL) ---
const getLShapeCoords = (index: number) => {
  if (!isMenuOpen.value) return { x: 0, y: 0 }
  
  // Membagi menu: Index Genap ke Atas (Vertikal), Index Ganjil ke Kiri (Horizontal)
  const isVertical = index % 2 === 0;
  
  // Menentukan urutan jarak dari pusat (tombol ke-1, ke-2, dst di masing-masing garis)
  const step = Math.floor(index / 2) + 1;
  
  // Jarak antar tombol (48px ukuran tombol + 12px margin = 60px)
  const gap = 60; 

  return { 
    x: isVertical ? 0 : -step * gap, // Jika vertikal, X tetap 0. Jika horizontal, X geser kiri.
    y: isVertical ? -step * gap : 0  // Jika vertikal, Y geser atas. Jika horizontal, Y tetap 0.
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

    <div class="fixed bottom-12 right-12 z-[100]">
      <div class="relative flex items-center justify-center">
        
        <button 
          v-for="(item, index) in menuItems" 
          :key="item.id"
          @click="item.id === 'theme' ? toggleTheme() : null"
          :class="[
            'absolute w-12 h-12 rounded-full shadow-xl flex items-center justify-center border group hover:z-[120] hover:scale-110 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)]',
            item.color ? item.color : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-primary',
            isMenuOpen ? 'opacity-100' : 'opacity-0 scale-50 pointer-events-none'
          ]"
          :style="{
            transform: isMenuOpen 
              ? `translate(${getLShapeCoords(index).x}px, ${getLShapeCoords(index).y}px) rotate(0deg)` 
              : `translate(0px, 0px) rotate(-180deg)`,
            // Delay selang-seling agar keluar berpasangan sejajar (simetris)
            transitionDelay: isMenuOpen ? `${(Math.floor(index / 2) + 1) * 40}ms` : '0ms'
          }"
        >
          <span class="select-none material-symbols-outlined text-xl">
            {{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}
          </span>
          
          <span 
            class="absolute px-3 py-1.5 bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-[10px] font-black uppercase tracking-widest rounded-lg opacity-0 group-hover:opacity-100 transition-all duration-300 whitespace-nowrap shadow-xl pointer-events-none z-[130]"
            :class="index % 2 === 0 
              ? 'right-[calc(100%+14px)] top-1/2 -translate-y-1/2' 
              : 'bottom-[calc(100%+14px)] left-1/2 -translate-x-1/2'"
          >
            {{ item.name }}
          </span>
        </button>

        <button @click="toggleMenu" :class="['fab-trigger', isMenuOpen ? 'bg-red-600 rotate-[225deg]' : 'bg-primary']">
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

.fab-trigger {
  @apply w-16 h-16 rounded-full flex items-center justify-center transition-all duration-700 z-[150] shadow-2xl active:scale-90;
}

button {
  will-change: transform, opacity, z-index;
}
</style>