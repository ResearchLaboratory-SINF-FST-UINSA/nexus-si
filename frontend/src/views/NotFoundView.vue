<script setup lang="ts">
import { ref, shallowRef, onMounted, computed, onUnmounted } from 'vue'
import { RouterLink } from 'vue-router'


const isDark = ref(false)
const MAX_PARTICLES = 120; // Batas maksimal
const SPAWN_INTERVAL = 10; // 


import BoltMenu from '@/components/BoltMenu.vue'

// Tambahkan ref baru untuk mendeteksi elemen dock
const dockRef = ref<HTMLElement | null>(null)


const isBoltMenuOpen = ref(false)
const handleBoltMenuToggle = (isOpen: boolean) => {
  isBoltMenuOpen.value = isOpen // Update status di induk
}



const applyTheme = (dark: boolean) => {
  isDark.value = dark
  document.documentElement.classList.toggle('dark', dark)
  localStorage.setItem('theme', dark ? 'dark' : 'light')
}

const toggleTheme = () => applyTheme(!isDark.value)

// --- 🧲 SISTEM PARTIKEL SWARM (MENGORBIT MOUSE) ---
interface Particle {
  id: number;
  type: 'circle' | 'square' | 'triangle' | 'star';
  x: number;
  y: number;
  vx: number;
  vy: number;
  size: number;
  colorClass: string;
  rotation: number;
  rotSpeed: number;
  orbitRadius: number;
  orbitAngle: number;
  orbitSpeed: number;
}

// PERBAIKAN PENTING: Gunakan shallowRef agar Vue tidak memonitor setiap perubahan piksel per detik, performa 100x lebih enteng!
const particles = shallowRef<Particle[]>([])
const mouse = { x: -1000, y: -1000 } 

// PERBAIKAN TS: Definisi tipe data eksplisit
let animationFrameId: number = 0;
let spawnTimer: ReturnType<typeof setInterval> | null = null;

// PERBAIKAN TS: Mengembalikan objek secara ketat (strict) bertipe Particle
const createParticle = (isInitial: boolean = false): Particle => {
  const types: ('circle' | 'square' | 'triangle' | 'star')[] = ['circle', 'square', 'triangle', 'star']
  const colors = [
    // 'text-blue-500/40 dark:text-blue-400/40', 
    // 'text-purple-500/40 dark:text-purple-400/40', 
    // 'text-emerald-500/40 dark:text-emerald-400/40', 
    // 'text-cyan-500/40 dark:text-cyan-400/40', 
    'text-slate-400/50 dark:text-slate-500/50',
    'text-slate-400/40 dark:text-slate-500/40', // Abu-abu muda, transparan
    'text-slate-500/50 dark:text-slate-600/50', // Sedikit lebih gelap
    'text-slate-600/60 dark:text-slate-700/60', // Paling gelap di antara partikel
    'text-slate-400/60 dark:text-slate-400/60', // Terang tapi lebih pekat
    'text-slate-500/40 dark:text-slate-600/40'  // Sedang
  ]
  
  const x = isInitial ? Math.random() * window.innerWidth : (Math.random() > 0.5 ? -20 : window.innerWidth + 20);
  const y = isInitial ? Math.random() * window.innerHeight : Math.random() * window.innerHeight;

  return {
    id: Date.now() + Math.random(),
    type: types[Math.floor(Math.random() * types.length)]!,
    x,
    y,
    vx: (Math.random() - 0.5) * 2, 
    vy: (Math.random() - 0.5) * 2, 
    size: Math.random() * 20 + 8,    
    colorClass: colors[Math.floor(Math.random() * colors.length)]!,
    rotation: Math.random() * 360,
    rotSpeed: (Math.random() - 0.5) * 5, 
    orbitRadius: Math.random() * 500 + 5, 
    orbitAngle: Math.random() * Math.PI * 2,
    orbitSpeed: (Math.random() - 0.5) * 0.08
  }
}

const initParticles = () => {
  // Gunakan array sementara agar tidak memicu reaktivitas berulang kali saat inisialisasi
  const initialParticles: Particle[] = []
  for (let i = 0; i < 40; i++) {
    initialParticles.push(createParticle(true))
  }
  particles.value = initialParticles
  
  spawnTimer = setInterval(() => {
    if (particles.value.length < MAX_PARTICLES) {
      // Buat array baru untuk trigger update shallowRef
      particles.value = [...particles.value, createParticle(false)]
    }
  }, SPAWN_INTERVAL); 
}

const updateParticles = () => {
  // Update lokasi dan memfilter partikel yang keluar layar secara bersamaan
  particles.value = particles.value.filter(p => {
    p.rotation += p.rotSpeed
    const dxMouse = mouse.x - p.x
    const dyMouse = mouse.y - p.y
    const distanceToMouse = Math.sqrt(dxMouse * dxMouse + dyMouse * dyMouse)
    const maxDist = 600 

    if (distanceToMouse < maxDist && mouse.x !== -1000) {
      p.orbitAngle += p.orbitSpeed;
      const targetX = mouse.x + Math.cos(p.orbitAngle) * p.orbitRadius;
      const targetY = mouse.y + Math.sin(p.orbitAngle) * p.orbitRadius;
      p.x += (targetX - p.x) * 0.08; 
      p.y += (targetY - p.y) * 0.08;
    } else {
      p.x += p.vx
      p.y += p.vy
    }

    // Mempertahankan partikel yang masih berada di dalam area batas visual
    return !(p.x < -100 || p.x > window.innerWidth + 100 || p.y < -100 || p.y > window.innerHeight + 100);
  });

  animationFrameId = requestAnimationFrame(updateParticles)
}

const onMouseMove = (e: MouseEvent) => {
  mouse.x = e.clientX
  mouse.y = e.clientY
}

const onMouseLeave = () => {
  mouse.x = -1000
  mouse.y = -1000
}

onMounted(() => {
  const saved = localStorage.getItem('theme')
  applyTheme(saved ? saved === 'dark' : window.matchMedia('(prefers-color-scheme: dark)').matches)
  
  initParticles()
  updateParticles()
  window.addEventListener('mousemove', onMouseMove)
  document.addEventListener('mouseleave', onMouseLeave)

})

onUnmounted(() => {
  if (spawnTimer) clearInterval(spawnTimer);
  window.removeEventListener('mousemove', onMouseMove)
  document.removeEventListener('mouseleave', onMouseLeave)
  cancelAnimationFrame(animationFrameId)

})
</script>

<template>
  <div @contextmenu.prevent class=" select-none min-h-screen bg-slate-50 dark:bg-slate-950 flex items-center justify-center p-6 overflow-hidden relative transition-colors duration-500">
    
    <div class="fixed inset-0 pointer-events-none z-0 overflow-hidden mix-blend-multiply dark:mix-blend-screen opacity-60 dark:opacity-40">
      <div class="absolute top-0 -left-10 w-[500px] h-[500px] bg-blue-400 rounded-full mix-blend-multiply dark:mix-blend-screen filter blur-[150px] animate-blob"></div>
      <div class="absolute top-0 -right-10 w-[400px] h-[400px] bg-cyan-300 dark:bg-cyan-600 rounded-full mix-blend-multiply dark:mix-blend-screen filter blur-[150px] animate-blob animation-delay-2000"></div>
      <div class="absolute -bottom-32 left-1/4 w-[600px] h-[600px] bg-indigo-300 dark:bg-indigo-600 rounded-full mix-blend-multiply dark:mix-blend-screen filter blur-[150px] animate-blob animation-delay-4000"></div>
    </div>

    <div class="fixed inset-0 pointer-events-none z-0 overflow-hidden">
      <div 
        v-for="p in particles" 
        :key="p.id"
        class="absolute will-change-transform drop-shadow-sm"
        :class="p.colorClass"
        :style="{
          width: `${p.size}px`,
          height: `${p.size}px`,
          transform: `translate(${p.x}px, ${p.y}px) rotate(${p.rotation}deg)`
        }"
      >
        <svg v-if="p.type === 'circle'" viewBox="0 0 24 24" fill="currentColor"><circle cx="12" cy="12" r="10" /></svg>
        <svg v-else-if="p.type === 'square'" viewBox="0 0 24 24" fill="currentColor"><rect x="4" y="4" width="16" height="16" rx="2" /></svg>
        <svg v-else-if="p.type === 'triangle'" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2L22 20H2L12 2Z" /></svg>
        <svg v-else-if="p.type === 'star'" viewBox="0 0 24 24" fill="currentColor"><path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" /></svg>
      </div>
    </div>


<!-- tambahkan :class :class="{ 'blur-sm scale-95 opacity-50 pointer-events-none': isBoltMenuOpen }"  -->
    <div class="max-w-md w-full text-center relative z-10 transition-all duration-500"
      :class="{ 'blur-sm scale-95 opacity-50 pointer-events-none': isBoltMenuOpen }" 
      >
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
          <RouterLink to="/" class="btn-primary pointer-events-auto">
            <span class="select-none material-symbols-outlined text-xl transition-transform">west</span>
            Kembali ke Dashboard
          </RouterLink>
          <a href="https://github.com/ResearchLaboratory-SINF-FST-UINSA/nexus-si" target="_blank" class="btn-secondary pointer-events-auto">
            Laporkan Bug
          </a>
        </div>

        <div class="mt-16 pt-8 border-t border-slate-200 dark:border-slate-900 text-[10px] font-black text-slate-400 uppercase tracking-[0.2em]">
          FST UIN Sunan Ampel Surabaya • System Information
        </div>
     
    </div>

      <div ref="dockRef" class="fixed bottom-8 right-8 z-[100] pointer-events-auto">
        <div class="relative flex items-end justify-end">
          <BoltMenu @menu-toggle="handleBoltMenuToggle" />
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

.hide-scrollbar {
  -ms-overflow-style: none;
  scrollbar-width: none;
}
.hide-scrollbar::-webkit-scrollbar {
  display: none;
}

.will-change-transform {
  will-change: transform;
}

/* KUNCI EFEK BACKGROUND GELEMBUNG (BLOB) ANIMASI */
@keyframes blob {
  0% { transform: translate(0px, 0px) scale(1); }
  33% { transform: translate(30px, -50px) scale(1.1); }
  66% { transform: translate(-20px, 20px) scale(0.9); }
  100% { transform: translate(0px, 0px) scale(1); }
}

.animate-blob {
  animation: blob 8s infinite alternate;
}

.animation-delay-2000 {
  animation-delay: 2s;
}

.animation-delay-4000 {
  animation-delay: 4s;
}
</style>