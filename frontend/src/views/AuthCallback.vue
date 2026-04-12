<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'

const router = useRouter()
const route = useRoute()

// Atur jumlah detik di sini (5 atau 10)
const countdown = ref(5) 
let timer: ReturnType<typeof setInterval> | null = null

const isDark = ref(false)

// Fungsi untuk menerapkan tema ke HTML dan menyimpannya
const applyTheme = (dark: boolean) => {
  isDark.value = dark
  
  // Menambahkan atau menghapus class 'dark' di tag <html> (untuk Tailwind)
  document.documentElement.classList.toggle('dark', dark)
  
  // Simpan pilihan ke storage browser
  localStorage.setItem('theme', dark ? 'dark' : 'light')
}

// Fungsi tombol toggle (Opsional, jika kamu mau pasang tombol ganti tema di layar loading)
const toggleTheme = () => {
  applyTheme(!isDark.value)
}

onMounted(() => {
  // === 1. CEK DAN TERAPKAN TEMA SECEPATNYA SAAT HALAMAN DIBUKA ===
  const savedTheme = localStorage.getItem('theme')

  if (savedTheme) {
    // Jika ada di storage, ikuti pilihan user
    applyTheme(savedTheme === 'dark')
  } else {
    // Jika tidak ada, ikuti mode OS (Windows/Mac/Android)
    const isSystemDark = window.matchMedia('(prefers-color-scheme: dark)').matches
    applyTheme(isSystemDark)
  }

  // === 2. LOGIKA AUTHENTIKASI DAN REDIRECT ===
  const token = route.query.token as string
  
  // Simpan token secepatnya (jika ada) agar aman
  if (token) {
    localStorage.setItem('auth_token', token)
  }

  // Mulai Timer Mundur
  timer = setInterval(() => {
    countdown.value-- // Kurangi 1 detik

    // Jika timer mencapai 0, hentikan hitungan dan jalankan redirect
    if (countdown.value <= 0) {
      if (timer) clearInterval(timer) // Hentikan interval
      
      // Redirect sesuai ketersediaan token
      if (token) {
        router.push('/')
      } else {
        router.push('/login')
      }
    }
  }, 1000) // 1000 milidetik = 1 detik
})

onUnmounted(() => {
  // HANYA hapus timer di sini untuk mencegah memory leak.
  if (timer) clearInterval(timer)
})
</script>

<template>
  <div class="flex flex-col items-center justify-center min-h-screen gap-4 text-center bg-white dark:bg-slate-950 transition-colors duration-500">
    <div class="w-12 h-12 border-4 border-slate-200 dark:border-slate-800 border-t-primary dark:border-t-primary rounded-full animate-spin mb-4"></div>
    
    <h1 class="text-2xl font-black text-slate-800 dark:text-slate-200">
      Authenticating...
    </h1>
    
    <p class="text-slate-500 dark:text-slate-400 font-medium">
      Mohon tunggu sebentar. Memverifikasi kredensial kamu...
    </p>

    <div class="mt-8 px-4 py-2 bg-slate-100 dark:bg-slate-900 rounded-lg border border-slate-200 dark:border-slate-800 text-sm font-bold text-slate-600 dark:text-slate-300">
      Mengarahkan otomatis dalam <span class="text-primary">{{ countdown }}</span> detik
    </div>
  </div>
</template>