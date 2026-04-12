<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

const isMenuOpen = ref(false)
const isDark = ref(false)

const menuItems = [
  { id: 'theme', name: 'Theme', icon: 'light_mode', color: 'bg-yellow-400 text-slate-900 border-yellow-500 shadow-yellow-500/40' },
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

// Menangani klik pada item menu
const handleAction = (id: string) => {
  if (id === 'theme') {
    toggleTheme()
  } else {
    console.log(`Action: ${id}`)
    // Tambahkan logika navigasi di sini jika perlu
  }
  // Opsional: Tutup panel setelah memilih aksi
  // isMenuOpen.value = false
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

    <div class="max-w-md w-full text-center relative z-10 transition-all duration-500" :class="{'blur-md scale-95 opacity-30': isMenuOpen}">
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

    <div class="fixed bottom-12 right-12 z-[100] flex items-end justify-end">
      
      <div 
        class="transition-all duration-500 ease-[cubic-bezier(0.4,0,0.2,1)] origin-bottom-right shadow-2xl overflow-hidden relative"
        :class="[
          isMenuOpen 
            ? 'w-[380px] h-[320px] md:w-[480px] md:h-[360px] rounded-3xl bg-white/80 dark:bg-slate-900/80 backdrop-blur-2xl border border-slate-200 dark:border-slate-800 p-6 pt-14' 
            : 'w-16 h-16 rounded-full bg-primary'
        ]"
      >
        
        <div 
          class="w-full h-full transition-opacity duration-300 grid grid-cols-5 gap-x-1 gap-y-3"
          :class="isMenuOpen ? 'opacity-100' : 'opacity-0 pointer-events-none'"
        >
          <button 
            v-for="item in menuItems" 
            :key="item.id"
            @click="handleAction(item.id)"
            class="group flex flex-col items-center justify-center text-center gap-1.5 p-1 rounded-xl transition hover:bg-slate-100 dark:hover:bg-slate-800 active:scale-95"
          >
            <div 
              class="w-11 h-11 flex items-center justify-center rounded-full border transition group-hover:scale-110"
              :class="[
                item.color ? item.color : 'bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700'
              ]"
            >
              <span class="select-none material-symbols-outlined text-xl">{{ item.icon }}</span>
            </div>
            <span class="text-[9px] font-extrabold uppercase tracking-widest text-slate-600 dark:text-slate-300 leading-tight">
              {{ item.name }}
            </span>
          </button>
        </div>

        <button 
          @click="toggleMenu" 
          class="absolute transition-all duration-500 ease-in-out flex items-center justify-center active:scale-90"
          :class="[
            isMenuOpen 
              ? 'top-3 right-3 w-9 h-9 rounded-xl bg-red-100 dark:bg-red-950 text-red-600 rotate-[180deg]' 
              : 'top-0 left-0 w-16 h-16 rounded-full bg-primary hover:bg-blue-600 text-white rotate-0'
          ]"
        >
          <span class="select-none material-symbols-outlined transition-transform duration-300" :class="isMenuOpen ? 'text-xl' : 'text-4xl'">
            {{ isMenuOpen ? 'close' : 'bolt' }}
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

button {
  /* Menjaga performa transisi */
  will-change: width, height, border-radius, background-color, transform, opacity;
}
</style>