<script setup lang="ts">
import { ref, onMounted, computed, onUnmounted } from 'vue'

const emit = defineEmits<{
  (e: 'menu-toggle', isOpen: boolean): void
}>()
const isMenuOpen = ref(false)
const isDark = ref(false)
const dockRef = ref<HTMLElement | null>(null)

// // --- LOGIKA SLIDING HOVER ---
// const vertHover = ref({ top: '0px', left: '0px', width: '0px', height: '0px', opacity: 0 })
// const horizHover = ref({ top: '0px', left: '0px', width: '0px', height: '0px', opacity: 0 })

// const moveVertHover = (e: MouseEvent) => {
//   const el = e.currentTarget as HTMLElement
//   vertHover.value = {
//     top: `${el.offsetTop}px`,
//     left: `${el.offsetLeft}px`,
//     width: `${el.offsetWidth}px`,
//     height: `${el.offsetHeight}px`,
//     opacity: 1
//   }
// }
// const leaveVertHover = () => { vertHover.value.opacity = 0 }

// const moveHorizHover = (e: MouseEvent) => {
//   const el = e.currentTarget as HTMLElement
//   horizHover.value = {
//     top: `${el.offsetTop}px`,
//     left: `${el.offsetLeft}px`,
//     width: `${el.offsetWidth}px`,
//     height: `${el.offsetHeight}px`,
//     opacity: 1
//   }
// }
// const leaveHorizHover = () => { horizHover.value.opacity = 0 }


// --- LOGIKA MOUSE TRACKING HOVER ---
const vertHover = ref({ top: '0px', opacity: 0 })
// const horizHover = ref({ left: '0px', opacity: 0 })
const horizHover = ref({ top: '0px', left: '0px', width: '0px', height: '0px', opacity: 0 })


const handleVertMouseMove = (e: MouseEvent) => {
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
  // Hitung posisi Y kursor relatif terhadap wadah dock
  const y = e.clientY - rect.top
  // Kurangi 24px agar kursor tepat berada di tengah lingkaran bayangan (karena ukuran w-12 = 48px)
  vertHover.value = { top: `${y - 24}px`, opacity: 1 }
}
const leaveVertHover = () => { vertHover.value.opacity = 0 }

const handleHorizMouseMove = (e: MouseEvent) => {
  const rect = (e.currentTarget as HTMLElement).getBoundingClientRect()
  // Hitung posisi X kursor relatif terhadap wadah dock
  const x = e.clientX - rect.left
  horizHover.value = { top: '0px', left: `${x - 24}px`, width: '0px', height: '0px', opacity: 1 }
}
const leaveHorizHover = () => { horizHover.value.opacity = 0 }

const moveHorizHover = (e: MouseEvent) => {
  const el = e.currentTarget as HTMLElement
  horizHover.value = {
    top: `${el.offsetTop}px`,
    left: `${el.offsetLeft}px`,
    width: `${el.offsetWidth}px`,
    height: `${el.offsetHeight}px`,
    opacity: 1
  }
}



// --- MENDETEKSI KLIK DI LUAR MENU ---
// const handleClickOutside = (event: MouseEvent) => {
//   if (isMenuOpen.value && dockRef.value && !dockRef.value.contains(event.target as Node)) {
//     isMenuOpen.value = false
//     emit('menu-toggle', false)
//   }
// }
const handleClickOutside = (event: MouseEvent) => {
  // Jika menu sedang tertutup atau dock belum ter-render, hentikan fungsi
  if (!isMenuOpen.value || !dockRef.value) return;

  const target = event.target as Element;

  // 1. Cek apakah yang diklik adalah area Dock/Bolt Menu itu sendiri
  const isClickInsideDock = dockRef.value.contains(target);

  // 2. PENGECUALIAN: Cek apakah yang diklik adalah Header atau Sidebar
  // target.closest() akan mencari tag <header> atau <aside> ke atas
  const isClickOnHeaderOrSidebar = target.closest('header, aside') !== null;

  // 3. Jika klik BUKAN di dalam dock DAN BUKAN di area pengecualian, baru tutup menu!
  if (!isClickInsideDock && !isClickOnHeaderOrSidebar) {
    isMenuOpen.value = false;
    emit('menu-toggle', false);
  }
}

// --- DATA MENU ---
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

const verticalItems = computed(() => menuItems.filter((_, i) => i % 2 === 0))
const horizontalItems = computed(() => menuItems.filter((_, i) => i % 2 !== 0))

// --- LOGIKA TEMA ---
const applyTheme = (dark: boolean) => {
  isDark.value = dark
  document.documentElement.classList.toggle('dark', dark)
  localStorage.setItem('theme', dark ? 'dark' : 'light')
}

const toggleTheme = () => applyTheme(!isDark.value)
const toggleMenu = () => {
  isMenuOpen.value = !isMenuOpen.value
  // 👇 Teriak ke induk status terbarunya (true/false)
  emit('menu-toggle', isMenuOpen.value)
}
// --- LIFECYCLE ---
onMounted(() => {
  // Cek tema saat komponen dimuat
  const saved = localStorage.getItem('theme')
  applyTheme(saved ? saved === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches)
  
  // Daftarkan event listener
  document.addEventListener('click', handleClickOutside)
})

onUnmounted(() => {
  // Bersihkan event listener agar tidak memory leak
  document.removeEventListener('click', handleClickOutside)
})
</script>

<!-- <template>
  <div ref="dockRef" class="fixed bottom-8 right-8 z-[100] pointer-events-auto select-none">
    <div class="relative flex items-end justify-end">
      
      <div 
        class="absolute bottom-[calc(100%+0.5rem)] right-0 w-16 bg-white/70 dark:bg-slate-900/70 backdrop-blur-2xl border border-slate-200 dark:border-slate-700 rounded-full flex flex-col-reverse items-center justify-start py-2 gap-1 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)] origin-bottom shadow-2xl overflow-y-auto hide-scrollbar"
        :class="isMenuOpen ? 'max-h-[60vh] md:max-h-[450px] opacity-100' : 'max-h-0 opacity-0 border-transparent'"
      >
        <button 
          v-for="item in verticalItems" 
          :key="item.id"
          @click="item.id === 'theme' ? toggleTheme() : null"
          class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-x-2 hover:scale-125 hover:my-1 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10 hover:z-50"
          :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
        >
          <span class="select-none material-symbols-outlined text-[22px]">{{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}</span>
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
          v-for="item in horizontalItems" 
          :key="item.id"
          @click="item.id === 'theme' ? toggleTheme() : null"
          class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-y-2 hover:scale-125 hover:mx-1 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10 hover:z-50"
          :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
        >
          <span class="select-none material-symbols-outlined text-[22px]">{{ item.icon }}</span>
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
        <span class="select-none material-symbols-outlined text-2xl text-white">{{ isMenuOpen ? 'add' : 'bolt' }}</span>
      </button>

    </div>
  </div>
</template> -->


<template>
  <div ref="dockRef" class="fixed bottom-8 right-8 z-[100] pointer-events-auto select-none">
    <div class="relative flex items-end justify-end">
      
      <!-- <div 
        @mouseleave="leaveVertHover"
        class="absolute bottom-[calc(100%+0.5rem)] right-0 w-16 bg-white/70 dark:bg-slate-900/70 backdrop-blur-2xl border border-slate-200 dark:border-slate-700 rounded-full flex flex-col-reverse items-center justify-start py-2 gap-1 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)] origin-bottom shadow-2xl overflow-y-auto hide-scrollbar"
        :class="isMenuOpen ? 'max-h-[60vh] md:max-h-[450px] opacity-100' : 'max-h-0 opacity-0 border-transparent'"
      >
        <div 
          class="absolute rounded-full bg-sky-100 dark:bg-sky-500/20 transition-all duration-300 ease-out pointer-events-none z-0"
          :style="vertHover"
        ></div>

        <button 
          v-for="item in verticalItems" 
          :key="item.id"
          @mouseenter="moveVertHover"
          @click="item.id === 'theme' ? toggleTheme() : null"
          class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-x-2 hover:scale-125 hover:my-1 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10"
          :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
        >
          <span class="select-none material-symbols-outlined text-[22px] transition-colors duration-300 group-hover:text-sky-500 dark:group-hover:text-sky-400">
            {{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}
          </span>
          <span class="absolute right-[calc(100%+14px)] px-3 py-1.5 bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-[10px] font-black uppercase tracking-widest rounded-md opacity-0 group-hover:opacity-100 transition-all duration-300 whitespace-nowrap shadow-xl pointer-events-none">
            {{ item.name }}
          </span>
        </button>
      </div> -->
      <div 
        @mousemove="handleVertMouseMove"
        @mouseleave="leaveVertHover"
        class="absolute bottom-[calc(100%+0.5rem)] right-0 w-16 bg-white/70 dark:bg-slate-900/70 backdrop-blur-2xl border border-slate-200 dark:border-slate-700 rounded-full flex flex-col-reverse items-center justify-start py-2 gap-1 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)] origin-bottom shadow-2xl overflow-y-auto hide-scrollbar"
        :class="isMenuOpen ? 'max-h-[60vh] md:max-h-[450px] opacity-100' : 'max-h-0 opacity-0 border-transparent'"
      >
        <div 
          class="absolute left-2 w-12 h-12 rounded-full bg-sky-100 dark:bg-sky-500/20 transition-opacity duration-300 pointer-events-none z-0"
          :style="{ top: vertHover.top, opacity: vertHover.opacity }"
        ></div>

        <button 
          v-for="item in verticalItems" 
          :key="item.id"
          @click="item.id === 'theme' ? toggleTheme() : null"
          class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-x-2 hover:scale-125 hover:my-1 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10 hover:z-50"
          :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
        >
          <span class="select-none material-symbols-outlined text-[22px] transition-colors duration-300 group-hover:text-sky-500 dark:group-hover:text-sky-400">
            {{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}
          </span>
          <span class="absolute right-[calc(100%+14px)] px-3 py-1.5 bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-[10px] font-black uppercase tracking-widest rounded-md opacity-0 group-hover:opacity-100 transition-all duration-300 whitespace-nowrap shadow-xl pointer-events-none">
            {{ item.name }}
          </span>
        </button>
      </div>

      <div 
        @mousemove="handleHorizMouseMove"
        @mouseleave="leaveHorizHover"
        class="absolute right-[calc(100%+0.5rem)] bottom-0 h-16 bg-white/70 dark:bg-slate-900/70 backdrop-blur-2xl border border-slate-200 dark:border-slate-700 rounded-full flex flex-row-reverse items-center justify-start px-2 gap-1 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)] origin-right shadow-2xl overflow-x-auto hide-scrollbar"
        :class="isMenuOpen ? 'max-w-[70vw] md:max-w-[400px] opacity-100' : 'max-w-0 opacity-0 border-transparent'"
      >
        <div 
          class="absolute top-2 w-12 h-12 rounded-full bg-sky-100 dark:bg-sky-500/20 transition-opacity duration-300 pointer-events-none z-0"
          :style="{ left: horizHover.left, opacity: horizHover.opacity }"
        ></div>

        <button 
          v-for="item in horizontalItems" 
          :key="item.id"
          @click="item.id === 'theme' ? toggleTheme() : null"
          class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-y-2 hover:scale-125 hover:mx-1 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10 hover:z-50"
          :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
        >
          <span class="select-none material-symbols-outlined text-[22px] transition-colors duration-300 group-hover:text-sky-500 dark:group-hover:text-sky-400">
            {{ item.icon }}
          </span>
          <span class="absolute bottom-[calc(100%+14px)] px-3 py-1.5 bg-slate-900 dark:bg-white text-white dark:text-slate-900 text-[10px] font-black uppercase tracking-widest rounded-md opacity-0 group-hover:opacity-100 transition-all duration-300 whitespace-nowrap shadow-xl pointer-events-none">
            {{ item.name }}
          </span>
        </button>
      </div>
      <div 
        @mouseleave="leaveHorizHover"
        class="absolute right-[calc(100%+0.5rem)] bottom-0 h-16 bg-white/70 dark:bg-slate-900/70 backdrop-blur-2xl border border-slate-200 dark:border-slate-700 rounded-full flex flex-row-reverse items-center justify-start px-2 gap-1 transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)] origin-right shadow-2xl overflow-x-auto hide-scrollbar"
        :class="isMenuOpen ? 'max-w-[70vw] md:max-w-[400px] opacity-100' : 'max-w-0 opacity-0 border-transparent'"
      >
        <div 
          class="absolute rounded-full bg-sky-100 dark:bg-sky-500/20 transition-all duration-300 ease-out pointer-events-none z-0"
          :style="horizHover"
        ></div>

        <button 
          v-for="item in horizontalItems" 
          :key="item.id"
          @mouseenter="moveHorizHover"
          @click="item.id === 'theme' ? toggleTheme() : null"
          class="relative group shrink-0 w-12 h-12 flex items-center justify-center rounded-full transition-all duration-300 hover:-translate-y-2 hover:scale-125 hover:mx-1 hover:bg-white dark:hover:bg-slate-800 hover:shadow-lg z-10"
          :class="item.color ? item.color : 'text-slate-600 dark:text-slate-300'"
        >
          <span class="select-none material-symbols-outlined text-[22px] transition-colors duration-300 group-hover:text-sky-500 dark:group-hover:text-sky-400">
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
        <span class="select-none material-symbols-outlined text-2xl text-white">{{ isMenuOpen ? 'add' : 'bolt' }}</span>
      </button>

    </div>
  </div>
</template>
<style scoped>
.material-symbols-outlined {
  font-variation-settings: 'FILL' 0, 'wght' 600, 'GRAD' 0, 'opsz' 24;
}

.hide-scrollbar {
  -ms-overflow-style: none;
  scrollbar-width: none;
}
.hide-scrollbar::-webkit-scrollbar {
  display: none;
}
</style>