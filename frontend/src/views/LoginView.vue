<script setup lang="ts">
import { ref, onMounted } from 'vue'

// --- State Management ---
const username = ref('')
const password = ref('')
const showPassword = ref(false)
const isDark = ref(false)
const isForgotModalOpen = ref(false)

// --- Logic: Theme Switcher ---
const toggleTheme = () => {
  isDark.value = !isDark.value
  if (isDark.value) {
    document.documentElement.classList.add('dark')
    localStorage.setItem('theme', 'dark')
  } else {
    document.documentElement.classList.remove('dark')
    localStorage.setItem('theme', 'light')
  }
}

onMounted(() => {
  const savedTheme = localStorage.getItem('theme')
  // Default light mode, kecuali ada save-an dark
  if (savedTheme === 'dark') {
    isDark.value = true
    document.documentElement.classList.add('dark')
  } else {
    isDark.value = false
    document.documentElement.classList.remove('dark')
  }
})

// --- Logic: Auth ---
const handleGitHubLogin = async () => {
  try {
    const response = await fetch("https://api-nexus.61262.online/api/v1/auth/github/login");
    const data = await response.json();
    
    if (data.auth_url) {
      // Pindahkan halaman ke URL yang diberikan backend
      window.location.href = data.auth_url;
    }
  } catch (error) {
    console.error("Gagal mendapatkan URL Login:", error);
  }
};

// const handleGitHubLogin = () => {
//   // Tidak perlu fetch, langsung lempar browser ke API
//   window.location.href = "https://api-nexus.61262.online/api/v1/auth/github/login";
// };

const handleLogin = () => {
  console.log('Login manual:', username.value)
}
</script>

<template>
  <div class="font-body bg-surface dark:bg-slate-950 text-on-surface min-h-screen flex items-center justify-center p-6 selection:bg-secondary-container transition-colors duration-500">
    
    <button 
      @click="toggleTheme"
      class="fixed bottom-6 right-6 z-50 w-12 h-12 rounded-full bg-surface-container-lowest dark:bg-slate-800 ambient-shadow flex items-center justify-center hover:scale-110 active:scale-95 transition-all duration-300 border border-primary/10"
    >
      <span class="select-none material-symbols-outlined text-primary dark:text-yellow-400">
        {{ isDark ? 'light_mode' : 'dark_mode' }}
      </span>
    </button>

    <div class="fixed inset-0 z-0 overflow-hidden pointer-events-none">
      <div class="absolute inset-0 bg-gradient-to-br from-primary-fixed to-surface-bright dark:from-slate-900 dark:to-slate-950"></div>
      <div class="absolute inset-0 tech-pattern opacity-40"></div>
      <div class="absolute -top-[10%] -left-[10%] w-[40%] h-[40%] bg-primary/5 rounded-full blur-[120px]"></div>
    </div>

    <main class="relative z-10 w-full max-w-md">
      <div class="bg-surface-container-lowest dark:bg-slate-900 rounded-xl ambient-shadow overflow-hidden transition-all duration-300 border border-black/5 dark:border-white/5">
        
        <div class="px-8 pt-10 pb-6 text-center">
          <div class="inline-flex items-center justify-center w-16 h-16 rounded-xl bg-gradient-to-br from-primary to-primary-container mb-6 ambient-shadow">
            <span class="select-none material-symbols-outlined text-on-primary text-4xl" style="font-variation-settings: 'FILL' 1;">
              school
            </span>
          </div>
          <h1 class="font-headline text-3xl font-extrabold tracking-tighter text-primary dark:text-blue-400 mb-1">
            Nexus-SI
          </h1>
          <p class="text-on-surface-variant dark:text-slate-400 font-medium tracking-tight text-sm uppercase">
            Faculty of Science and Technology
          </p>
        </div>

        <div class="px-8 pb-10">
          <div class="mb-6">
            <button 
              @click="handleGitHubLogin"
              class="w-full flex items-center justify-center gap-3 bg-slate-900 dark:bg-white text-white dark:text-slate-900 font-bold py-3.5 px-6 rounded-lg hover:translate-y-[-2px] transition-all ambient-shadow"
            >
              <i class="devicon-github-original text-xl"></i>
              Sign In with GitHub
            </button>
          </div>

          <div class="flex items-center gap-3 mb-6 opacity-30">
            <div class="h-[1px] flex-1 bg-outline"></div>
            <span class="text-[10px] font-bold uppercase tracking-widest dark:text-white">Or academic ID</span>
            <div class="h-[1px] flex-1 bg-outline"></div>
          </div>

          <form @submit.prevent="handleLogin" class="space-y-5">
            <div class="space-y-2">
              <label class="block text-xs font-bold text-on-surface-variant dark:text-slate-300 uppercase tracking-wider ml-1">Username</label>
              <div class="relative group">
                <div class="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                  <span class="select-none material-symbols-outlined text-outline text-lg group-focus-within:text-primary transition-colors">person</span>
                </div>
                <input v-model="username" type="text" placeholder="Enter your academic ID" class="block w-full pl-10 pr-4 py-3 bg-surface-container-low dark:bg-slate-950 border-b-2 border-outline-variant dark:border-slate-700 focus:border-primary focus:ring-0 transition-all text-on-surface dark:text-white outline-none rounded-t-lg" required />
              </div>
            </div>

            <div class="space-y-2">
              <label class="block text-xs font-bold text-on-surface-variant dark:text-slate-300 uppercase tracking-wider ml-1">Password</label>
              <div class="relative group">
                <div class="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none">
                  <span class="select-none material-symbols-outlined text-outline text-lg group-focus-within:text-primary transition-colors">lock</span>
                </div>
                <input v-model="password" :type="showPassword ? 'text' : 'password'" placeholder="••••••••" class="block w-full pl-10 pr-12 py-3 bg-surface-container-low dark:bg-slate-950 border-b-2 border-outline-variant dark:border-slate-700 focus:border-primary focus:ring-0 transition-all text-on-surface dark:text-white outline-none rounded-t-lg" required />
                <button type="button" @click="showPassword = !showPassword" class="absolute inset-y-0 right-0 pr-3 flex items-center text-outline hover:text-primary transition-colors">
                  <span class="select-none material-symbols-outlined text-lg">{{ showPassword ? 'visibility_off' : 'visibility' }}</span>
                </button>
              </div>
            </div>

            <div class="pt-2">
              <button type="submit" class="w-full flex items-center justify-center gap-3 bg-gradient-to-br from-primary to-primary-container text-on-primary font-semibold py-4 px-6 rounded-lg ambient-shadow hover:translate-y-[-2px] active:scale-[0.98] transition-all">
                <span class="select-none material-symbols-outlined text-xl" style="font-variation-settings: 'FILL' 1;">vpn_key</span>
                Sign In
              </button>
            </div>

            <div class="flex flex-col gap-4 items-center pt-4">
              <button type="button" @click="isForgotModalOpen = true" class="text-sm font-semibold text-primary dark:text-blue-400 hover:underline underline-offset-4 decoration-2">
                Forgot Password?
              </button>
              <div class="flex items-center gap-2 px-3 py-1.5 bg-surface-container dark:bg-slate-800 rounded-full">
                <div class="w-2 h-2 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.5)]"></div>
                <span class="text-[10px] font-medium text-on-surface-variant dark:text-slate-400">All services operational</span>
              </div>
            </div>
          </form>
        </div>
      </div>
      <footer class="mt-8 flex flex-col items-center gap-4">
        <div class="flex items-center gap-6">
          <img 
            alt="University Logo" 
            class="w-10 h-10 object-contain grayscale opacity-50 contrast-125 hover:opacity-100 transition-opacity duration-300" 
            src="https://uinsa.ac.id/wp-content/uploads/2022/01/cropped-cropped-Universitas-Islam-negeri-UIN-Sunan-Ampel-Logo-4.png"
          />
          <img 
            alt="University Logo" 
            class="w-10 h-10 object-contain grayscale opacity-50 contrast-125 hover:opacity-100 transition-opacity duration-300" 
            src="https://uinsa.ac.id/wp-content/uploads/2025/11/sinf-high-resolution-logo-color-on-transparent-background.png"
          />
          <img 
            alt="University Logo" 
            class="w-10 h-10 object-contain grayscale opacity-50 contrast-125 hover:opacity-100 transition-opacity duration-300" 
            src="https://uinsa.ac.id/wp-content/uploads/2023/06/LOGO-HIMAPROSIF-UINSA-300x300.png"
          />
          <img 
            alt="University Logo" 
            class="w-10 h-10 object-contain grayscale opacity-50 contrast-125 hover:opacity-100 transition-opacity duration-300" 
            src="https://ugc.production.linktr.ee/npvNQB0TSZK1d28of1F2_ov5MmP8G3Bh07mrd?io=true&size=avatar-v3_00x0.png"
          />
          
          <div class="w-[1px] h-4 bg-outline-variant dark:bg-slate-700"></div>
          
          <button class="flex items-center gap-2 text-on-surface-variant/60 dark:text-slate-500 text-xs font-medium hover:text-primary dark:hover:text-blue-400 transition-colors">
            <span class="select-none material-symbols-outlined text-sm">language</span>
            <span>English (US)</span>
          </button>
        </div>

        <p class="text-[10px] text-on-surface-variant/40 dark:text-slate-600 text-center leading-relaxed max-w-[280px] uppercase tracking-tighter">
          © 2026 Nexus Scholastic Intelligence Framework.<br/>
          Designed & Powered by Center for Information Systems, UINSA.
        </p>
      </footer>
    </main>

    <Transition name="fade">
      <div v-if="isForgotModalOpen" class="fixed inset-0 z-[100] flex items-center justify-center p-6 bg-slate-950/60 backdrop-blur-sm">
        <div class="bg-surface-container-lowest dark:bg-slate-900 w-full max-w-sm rounded-xl p-8 ambient-shadow border border-white/10">
          <h3 class="text-xl font-bold text-primary dark:text-blue-400 mb-2">Reset Password</h3>
          <p class="text-sm text-on-surface-variant dark:text-slate-400 mb-6">Instruksi pemulihan akan dikirim ke email universitas Anda.</p>
          <input type="email" placeholder="nim@student.uinsa.ac.id" class="w-full px-4 py-3 bg-surface-container-low dark:bg-slate-950 border-b-2 border-primary outline-none mb-6 dark:text-white rounded-t-lg" />
          <div class="flex gap-3">
            <button @click="isForgotModalOpen = false" class="flex-1 py-3 text-sm font-bold text-on-surface-variant dark:text-slate-400">Batal</button>
            <button class="flex-1 py-3 bg-primary text-white rounded-lg text-sm font-bold">Kirim</button>
          </div>
        </div>
      </div>
    </Transition>

    <div class="fixed bottom-12 left-12 hidden lg:block max-w-sm">
      <div class="bg-surface-container-lowest/40 dark:bg-slate-900/40 glass-effect p-6 rounded-xl border-l-4 border-primary">
        <h3 class="font-headline font-bold text-primary dark:text-blue-400 mb-2">Digital Atelier of Knowledge</h3>
        <p class="text-xs text-on-surface-variant dark:text-slate-400 leading-relaxed">
          Experience the next generation of academic management.
        </p>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Style tetap sama sesuai permintaan */
.material-symbols-outlined {
  font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
  display: inline-block;
  line-height: 1;
  text-transform: none;
  letter-spacing: normal;
  word-wrap: normal;
  white-space: nowrap;
  direction: ltr;
}

.tech-pattern {
  background-color: transparent;
  background-image: radial-gradient(#1e40af 0.5px, transparent 0.5px);
  background-size: 24px 24px;
  mask-image: linear-gradient(to bottom, rgba(0,0,0,0.1), rgba(0,0,0,0));
  -webkit-mask-image: linear-gradient(to bottom, rgba(0,0,0,0.1), rgba(0,0,0,0));
}

.glass-effect {
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
}

.ambient-shadow {
  box-shadow: 0 20px 50px -12px rgba(0, 40, 142, 0.15);
}

/* Animasi Modal */
.fade-enter-active, .fade-leave-active { transition: opacity 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>