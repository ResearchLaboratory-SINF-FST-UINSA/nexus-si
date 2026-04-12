<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { RouterLink } from 'vue-router'

const isMenuOpen = ref(false)
const isDark = ref(false)

// --- Konfigurasi Tombol (Total 15) ---
const menuItems = [
  { id: 'theme', name: 'Switch Theme', icon: 'light_mode', color: 'bg-yellow-400 text-slate-900 border-yellow-500' },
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

const toggleMenu = () => {
  isMenuOpen.value = !isMenuOpen.value
}



// Fungsi untuk sinkronisasi tema dengan DOM dan LocalStorage
const applyTheme = (dark: boolean) => {
  isDark.value = dark
  if (dark) {
    document.documentElement.classList.add('dark')
    localStorage.setItem('theme', 'dark')
  } else {
    document.documentElement.classList.remove('dark')
    localStorage.setItem('theme', 'light')
  }
}

// // --- Logic Posisi Radial ---
// const getButtonStyle = (index: number) => {
//   if (!isMenuOpen.value) return { transform: 'translate(0, 0)', opacity: 0 }
  
//   const radius = 320; // Jarak dari tombol Bolt (semakin besar semakin renggang)
//   const totalItems = menuItems.length;
  
//   // Menghitung sudut untuk busur 90 derajat (dari atas ke kiri)
//   // Sudut start 270 deg (Top) ke 180 deg (Left)
//   const startAngle = 270; 
//   const endAngle = 180;
//   const angleStep = (startAngle - endAngle) / (totalItems - 1);
  
//   const angle = startAngle - (index * angleStep);
//   const radian = (angle * Math.PI) / 180;
  
//   const x = Math.cos(radian) * radius;
//   const y = Math.sin(radian) * radius;
  
//   return {
//     transform: `translate(${x.toFixed(2)}px, ${y.toFixed(2)}px)`,
//     opacity: 1,
//     transitionDelay: `${index * 30}ms` // Efek muncul berurutan (staggered)
//   }
// }

// --- Koordinat Path Khusus (X, Y) ---
// Kita tentukan titik per titik agar membentuk pola meliuk yang kamu inginkan
const getCoords = (i: number) => {
  if (!isMenuOpen.value) return { x: 0, y: 0 }
  
  const gap = 60; // Jarak antar tombol
  
  // Tombol 1-5: Menumpuk ke bawah (Vertical Stack)
  if (i < 5) {
    return { x: 0, y: -(400 - (i * gap)) } 
  }
  // Tombol 6-10: Muncul dari atas tombol 5, geser kanan dan naik
  if (i < 11) {
    const j = i - 5;
    return { x: (j * gap), y: -(140 + (j * 30)) }
  }
  // Tombol 11-15: Ke atas lalu meliuk ke kiri
  const k = i - 11;
  return { x: (300 - (k * gap)), y: -(350 + (k * 20)) }
}

const toggleTheme = () => {
  isDark.value = !isDark.value
  document.documentElement.classList.toggle('dark', isDark.value)
  localStorage.setItem('theme', isDark.value ? 'dark' : 'light')
}

// onMounted(() => {
//   // Cek settingan di LocalStorage Nexus
//   const savedTheme = localStorage.getItem('theme')
  
//   if (savedTheme) {
//     applyTheme(savedTheme === 'dark')
//   } else {
//     // Jika tidak ada, cek preferensi sistem OS
//     const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches
//     applyTheme(prefersDark)
//   }
// })
onMounted(() => {
  const saved = localStorage.getItem('theme')
  isDark.value = saved === 'dark' || (!saved && window.matchMedia('(prefers-color-scheme: dark)').matches)
  document.documentElement.classList.toggle('dark', isDark.value)
})
</script>

<template>
  <div class="min-h-screen bg-slate-50 dark:bg-slate-950 flex items-center justify-center p-6 overflow-hidden relative transition-colors duration-500">
    
    <div class="absolute top-1/4 -left-20 w-96 h-96 bg-primary/20 rounded-full blur-[120px] animate-pulse"></div>
    <div class="absolute bottom-1/4 -right-20 w-80 h-80 bg-blue-600/10 rounded-full blur-[100px]"></div>

    <div class="max-w-md w-full text-center relative z-10">
      <div class="relative inline-block mb-8">
        <span class="select-none material-symbols-outlined text-[120px] text-slate-200 dark:text-slate-800">
          router
        </span>
        <div class="absolute inset-0 flex items-center justify-center">
          <span class="select-none material-symbols-outlined text-4xl text-primary animate-bounce">
            question_mark
          </span>
        </div>
      </div>

      <h1 class="text-7xl font-black text-slate-900 dark:text-white tracking-tighter mb-4">
        404
      </h1>
      <h2 class="text-xl font-bold text-slate-800 dark:text-slate-200 mb-4 uppercase tracking-widest">
        Route Not Found
      </h2>
      
      <p class="text-slate-500 dark:text-slate-400 font-medium mb-10 leading-relaxed">
        Sepertinya paket data kamu tersesat di hop yang salah. Halaman yang kamu cari tidak ada di infrastruktur Nexus-SI.
      </p>

      <div class="flex flex-col sm:flex-row gap-4 justify-center">
        <RouterLink 
          to="/" 
          class="px-8 py-4 bg-primary hover:bg-blue-600 text-white rounded-2xl font-black text-sm transition-all shadow-xl shadow-primary/25 flex items-center justify-center gap-2 group"
        >
          <span class="select-none material-symbols-outlined text-xl group-hover:-translate-x-1 transition-transform">west</span>
          Kembali ke Dashboard
        </RouterLink>
        
        <a 
          href="https://github.com/ResearchLaboratory-SINF-FST-UINSA/nexus-si" 
          target="_blank"
          class="px-8 py-4 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 border border-slate-200 dark:border-slate-800 rounded-2xl font-black text-sm hover:bg-slate-50 dark:hover:bg-slate-800 transition-all flex items-center justify-center gap-2"
        >
          Laporkan Bug
        </a>
      </div>

      <div class="mt-16 pt-8 border-t border-slate-200 dark:border-slate-900">
        <p class="text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">
          FST UIN Sunan Ampel Surabaya • System Information
        </p>
      </div>
    </div>

    <!-- <div class="fixed bottom-8 right-8 flex flex-col gap-4 z-50">
      <button 
        @click="toggleTheme" 
        class="fab-secondary group relative" 
        title="Switch Theme"
      >
        <span class="select-none material-symbols-outlined text-2xl transition-transform duration-500" :class="{ 'rotate-180': isDark }">
          {{ isDark ? 'light_mode' : 'dark_mode' }}
        </span>
        <span class="absolute right-full mr-4 px-2 py-1 bg-slate-800 text-white text-[10px] rounded opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap">
          Mode {{ isDark ? 'Terang' : 'Gelap' }}
        </span>
      </button>

      <button class="fab-primary" title="Quick Provision">
        <span class="select-none material-symbols-outlined text-2xl">bolt</span>
      </button>
    </div> -->


    <!-- <div class="fixed bottom-8 right-8 flex flex-col items-center gap-4 z-50">
    
    <TransitionGroup name="speed-dial">
      <div v-if="isMenuOpen" class="flex flex-col gap-3 mb-2 items-center" key="menu-items">
        
        <button @click="toggleTheme" class="fab-sub group" title="Switch Theme">
          <span class="select-none material-symbols-outlined text-xl">{{ isDark ? 'light_mode' : 'dark_mode' }}</span>
          <span class="fab-label">Theme Mode</span>
        </button>

        <button class="fab-sub group" title="Quick VM">
          <span class="select-none material-symbols-outlined text-xl">computer</span>
          <span class="fab-label">Quick VM</span>
        </button>

        <button class="fab-sub group" title="Quick LXC">
          <span class="select-none material-symbols-outlined text-xl">box</span>
          <span class="fab-label">Quick LXC</span>
        </button>

        <button class="fab-sub group" title="Add Tunnel">
          <span class="select-none material-symbols-outlined text-xl">add_link</span>
          <span class="fab-label">New Tunnel</span>
        </button>

        <button class="fab-sub group" title="Add User">
          <span class="select-none material-symbols-outlined text-xl">person_add</span>
          <span class="fab-label">Invite User</span>
        </button>

        <button class="fab-sub group" title="Terminal">
          <span class="select-none material-symbols-outlined text-xl">terminal</span>
          <span class="fab-label">Node Shell</span>
        </button>

      </div>
    </TransitionGroup>

    <button 
      @click="toggleMenu" 
      :class="[
        'fab-primary transition-all duration-500',
        isMenuOpen ? 'rotate-[135deg] bg-red-600 shadow-red-500/40' : 'bg-primary'
      ]"
    >
      <span class="select-none material-symbols-outlined text-3xl">
        {{ isMenuOpen ? 'add' : 'bolt' }}
      </span>
    </button>

  </div> -->


  <!-- <div class="fixed bottom-10 right-10 z-[100]">

    
    <div class="relative">
      <button 
        v-for="(item, index) in menuItems" 
        :key="item.id"
        @click="item.id === 'theme' ? toggleTheme() : null"
        :style="getButtonStyle(index)"
        :class="[
          'absolute bottom-0 right-0 w-12 h-12 rounded-full shadow-xl flex items-center justify-center transition-all duration-500 border group',
          item.color ? item.color : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-primary hover:text-white'
        ]"
      >
        <span class="select-none material-symbols-outlined text-xl">
          {{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}
        </span>

        <span class="absolute right-full mr-4 px-3 py-1.5 bg-slate-900 text-white text-[10px] font-black uppercase tracking-widest rounded-lg opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap pointer-events-none shadow-2xl">
          {{ item.name }}
        </span>
      </button>
    </div>

    <button 
      @click="toggleMenu" 
      :class="[
        'relative w-16 h-16 rounded-full flex items-center justify-center transition-all duration-500 z-50 shadow-2xl',
        isMenuOpen ? 'bg-red-600 rotate-90' : 'bg-primary'
      ]"
    >
      <span class="select-none material-symbols-outlined text-3xl text-white">
        {{ isMenuOpen ? 'close' : 'bolt' }}
      </span>
    </button>
  </div> -->

  <div class="fixed bottom-10 right-10 z-[100]">
    
    <div class="relative flex items-center justify-center">
      <button 
        v-for="(item, index) in menuItems" 
        :key="item.id"
        @click="item.id === 'theme' ? toggleTheme() : null"
        :class="[
          'absolute w-12 h-12 rounded-full shadow-xl flex items-center justify-center border group transition-all duration-500 ease-[cubic-bezier(0.68,-0.55,0.265,1.55)]',
          item.color ? item.color : 'bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:bg-primary hover:text-white',
          isMenuOpen ? 'opacity-100 scale-100' : 'opacity-0 scale-0 pointer-events-none'
        ]"
        :style="{
          transform: `translate(${getCoords(index).x}px, ${getCoords(index).y}px)`,
          transitionDelay: isMenuOpen ? `${index * 60}ms` : `${(menuItems.length - index) * 40}ms`
        }"
      >
        <span class="select-none material-symbols-outlined text-xl">
          {{ item.id === 'theme' ? (isDark ? 'light_mode' : 'dark_mode') : item.icon }}
        </span>

        <span class="absolute right-full mr-4 px-3 py-1.5 bg-slate-900 text-white text-[10px] font-black uppercase tracking-widest rounded-lg opacity-0 group-hover:opacity-100 transition-opacity whitespace-nowrap shadow-2xl">
          {{ item.name }}
        </span>
      </button>

      <button 
        @click="toggleMenu" 
        :class="[
          'w-16 h-16 rounded-full flex items-center justify-center transition-all duration-700 z-50 shadow-2xl',
          isMenuOpen ? 'bg-red-600 rotate-[225deg]' : 'bg-primary'
        ]"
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
  font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
}

/* FAB Styles agar konsisten dengan MainLayout
.fab-primary {
  @apply w-16 h-16 bg-primary text-white rounded-full shadow-2xl flex items-center justify-center hover:scale-110 active:scale-95 transition-all;
} */
.fab-secondary {
  @apply w-14 h-14 bg-white dark:bg-slate-800 text-slate-900 dark:text-yellow-400 rounded-full shadow-xl flex items-center justify-center hover:scale-110 active:scale-95 border border-slate-200 dark:border-slate-700 transition-all;
}

/* Tombol Utama */
.fab-primary {
  @apply w-16 h-16 text-white rounded-full shadow-2xl flex items-center justify-center hover:scale-110 active:scale-95 z-50;
}

/* Tombol Kecil yang Muncul */
.fab-sub {
  @apply w-12 h-12 bg-white dark:bg-slate-800 text-slate-600 dark:text-slate-300 rounded-full shadow-lg flex items-center justify-center hover:bg-primary hover:text-white dark:hover:bg-blue-600 transition-all border border-slate-200 dark:border-slate-700 relative;
}

/* Label Tooltip di samping tombol */
.fab-label {
  @apply absolute right-full mr-4 px-3 py-1.5 bg-slate-900 text-white text-[10px] font-black uppercase tracking-widest rounded-lg opacity-0 group-hover:opacity-100 transition-opacity pointer-events-none whitespace-nowrap shadow-xl;
}

/* Animasi Speed Dial (Muncul satu-satu dari bawah) */
.speed-dial-enter-active,
.speed-dial-leave-active {
  transition: all 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
}

.speed-dial-enter-from,
.speed-dial-leave-to {
  opacity: 0;
  transform: translateY(20px) scale(0.5);
}
button {
  will-change: transform, opacity;
}

/* Animasi tertutup yang membalik urutan (Reverse Stagger) */
.transition-all {
  will-change: transform, opacity;
}

/* Efek Staggered (berurutan) bisa ditambahkan dengan CSS delay jika perlu */
</style>