<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { RouterView, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
const { t, locale } = useI18n()

const sidebarWidth = ref(256)
const lastWidth = ref(256) // Menyimpan memori lebar terakhir
const isResizing = ref(false)
const isLogoutModalOpen = ref(false)
const isDark = ref(false)
const router = useRouter()

const scrollToTop = () => {
  // Mencari elemen paling atas, biasanya <html> atau <body>
  document.documentElement.scrollTo({  // atau bisa pakai window.scrollTo({
    top: 0,
    behavior: 'smooth'
  });
};

import BoltMenu from '@/components/BoltMenu.vue'

// Tambahkan ref baru untuk mendeteksi elemen dock
const dockRef = ref<HTMLElement | null>(null)


const isBoltMenuOpen = ref(false)
const handleBoltMenuToggle = (isOpen: boolean) => {
  isBoltMenuOpen.value = isOpen // Update status di induk
}


// Threshold untuk menyembunyikan teks (Mini Sidebar)
const isCollapsed = computed(() => sidebarWidth.value < 180)

// --- Logic: Sidebar Resizer ---
const startResizing = () => {
  isResizing.value = true
  document.addEventListener('mousemove', handleMouseMove)
  document.addEventListener('mouseup', stopResizing)
  document.body.style.cursor = 'col-resize'
}

const toggleSidebar = () => {
  const MINI_WIDTH = 80
  const DEFAULT_OPEN_WIDTH = 256

  if (sidebarWidth.value > 120) { 
    // Jika lebar saat ini > 120px, kita anggap sedang "Terbuka"
    // Simpan posisi lebarnya, lalu tutup jadi mini
    lastWidth.value = sidebarWidth.value
    sidebarWidth.value = MINI_WIDTH
  } else {
    // Jika sedang mini atau sangat kecil, buka kembali
    // Jika 'lastWidth' ternyata terlalu kecil (dibawah 200px), 
    // paksa buka ke ukuran default supaya tidak membingungkan.
    sidebarWidth.value = lastWidth.value < 200 ? DEFAULT_OPEN_WIDTH : lastWidth.value
  }
  
  localStorage.setItem('sidebar-width', sidebarWidth.value.toString())
}

const handleMouseMove = (e: MouseEvent) => {
  if (!isResizing.value) return
  // Batas: 80px (Ikon saja) sampai 450px (Lebar)
  if (e.clientX >= 80 && e.clientX <= 450) {
    if (e.clientX > 200) {
    lastWidth.value = e.clientX // Selalu ingat posisi lebar terakhir yang "layak"
    }
    sidebarWidth.value = e.clientX
    localStorage.setItem('sidebar-width', sidebarWidth.value.toString())
  }
}

const stopResizing = () => {
  isResizing.value = false
  document.removeEventListener('mousemove', handleMouseMove)
  document.removeEventListener('mouseup', stopResizing)
  document.body.style.cursor = 'default'
}

// --- Logic: Theme ---
const toggleTheme = () => {
  isDark.value = !isDark.value
  document.documentElement.classList.toggle('dark', isDark.value)
  localStorage.setItem('theme', isDark.value ? 'dark' : 'light')
}

// --- Logic: Language Selector ---
const isLangMenuOpen = ref(false)
const languages = [
  { code: 'en', name: 'English', dir: 'ltr' },
  { code: 'id', name: 'Indonesia', dir: 'ltr' },
  { code: 'ar', name: 'العربية (Arabic)', dir: 'rtl' },
  { code: 'af', name: 'پښتو (Afghanistan)', dir: 'rtl' } // Menggunakan Pashto untuk Afghanistan
]



const currentLang = ref(languages[0])

// // Fungsi Penerjemah (Translator)
// const t = (key: keyof typeof dictionary['en']) => {
//   // Mengambil terjemahan berdasarkan bahasa aktif. Default fallback ke 'en' jika tidak ditemukan.
//   return dictionary[currentLang.value!.code as keyof typeof dictionary]?.[key] || dictionary['en'][key]
// }

// const selectLanguage = (lang: typeof languages[0]) => {
//   currentLang.value = lang
//   isLangMenuOpen.value = false
//   localStorage.setItem('language', lang.code)
  
//   // Mengatur arah baca LTR (Kiri-Kanan) atau RTL (Kanan-Kiri) di HTML
//   // document.documentElement.setAttribute('dir', lang.dir)
// }
const selectLanguage = (lang: any) => {
  // 1. Ubah tampilan teks di tombol dropdown
  currentLang.value = lang
  isLangMenuOpen.value = false
  
  // 2. Simpan ke storage agar saat di-refresh tidak hilang
  localStorage.setItem('language', lang.code)
  
  // 3. INI KUNCINYA 🔑: Beritahu vue-i18n untuk merender ulang seluruh teks!
  locale.value = lang.code 
}



const userProfile = ref({ display_name: 'Loading...', github_username: '', avatar_url: '',role: 'User' })

const fetchUser = async () => {
  const token = localStorage.getItem('auth_token')
  if (!token) return

  try {
    const response = await fetch("https://api-nexus.61262.online/api/v1/auth/me", {
      headers: { 'Authorization': `Bearer ${token}` }
    })
    if (response.ok) {
      userProfile.value = await response.json()
    }
  } catch (error) {
    console.error("Gagal mengambil profil:", error)
  }
}


// --- Logic: Logout ---
const handleLogout = async () => {
  const token = localStorage.getItem('auth_token')
  
  try {
    // 1. Panggil API Backend (Opsional tapi disarankan untuk Audit Log)
    await fetch("https://api-nexus.61262.online/api/v1/auth/logout", {
      method: "POST",
      headers: { 
        'Authorization': `Bearer ${token}`,
        'Content-Type': 'application/json'
      }
    })
  } catch (error) {
    console.error("Gagal memanggil API logout:", error)
  } finally {
    // 2. Apapun hasilnya, hapus token dari browser
    localStorage.removeItem('auth_token')
    
    // 3. Tutup modal dan lempar ke halaman login
    isLogoutModalOpen.value = false
    router.push('/login')
  }
}

onMounted(() => {
  fetchUser()
  const savedWidth = localStorage.getItem('sidebar-width')
  if (savedWidth) sidebarWidth.value = parseInt(savedWidth)

  const savedTheme = localStorage.getItem('theme')
  isDark.value = savedTheme === 'dark'
  document.documentElement.classList.toggle('dark', isDark.value)

  const savedLangCode = localStorage.getItem('language')
  if (savedLangCode) {
    const foundLang = languages.find(l => l.code === savedLangCode)
    if (foundLang) selectLanguage(foundLang)
  }
})

</script>

<template>
  <div class=" flex min-h-screen bg-surface dark:bg-slate-950 transition-colors duration-300">
    
    <aside 
    :style="{ width: sidebarWidth + 'px' }"
    :class="[
        'fixed left-0 top-0 h-screen bg-white dark:bg-slate-900 z-50 flex flex-col',
        'border-r border-slate-200 dark:border-slate-800',
        // Gabungkan shadow light dan dark mode di sini
        'shadow-[1px_0_0_0_rgba(0,0,0,0.05)] dark:shadow-[1px_0_0_0_rgba(255,255,255,0.05)]',
        { 'transition-all duration-300': !isResizing }
    ]"
    >
      <div 
        @mousedown="startResizing"
        @dblclick="toggleSidebar"
        class="absolute top-0 -right-[1px] w-[2px] h-full cursor-col-resize z-50 group"
        >
        <div 
            :class="[
            'w-[1px] h-full mx-auto transition-colors duration-300',
            isResizing ? 'bg-primary' : 'group-hover:bg-primary/50'
            ]"
        ></div>
        </div>

      <div class="select-none flex-1 flex flex-col pt-8 overflow-hidden">
        <div class="px-4 mb-10 flex items-center gap-4 overflow-hidden">
          <div class="w-12 h-12 shrink-0 rounded-xl bg-primary flex items-center justify-center ambient-shadow">
            <span class="select-none material-symbols-outlined text-white text-3xl">hub</span>
          </div>
          <div v-if="!isCollapsed" class="whitespace-nowrap overflow-hidden">
            <h1 class="text-xl font-black text-slate-900 dark:text-white tracking-tighter">Nexus-SI</h1>
            <p class="text-[11.3px] font-bold text-emerald-600 tracking-widest uppercase">FST UINSA</p>
          </div>
        </div>

        <nav class="px-2 space-y-2">
          <RouterLink to="/monitoring" class="nav-link" active-class="active">
            <span class="select-none material-symbols-outlined shrink-0">analytics</span>
            <span v-if="!isCollapsed" class="text-sm font-bold tracking-tight">{{ t('route.Monitoring') }}</span>
            
          </RouterLink>
          <RouterLink to="/" class="nav-link" exact-active-class="active">
            <span class="select-none material-symbols-outlined shrink-0">inventory_2</span>
            <span v-if="!isCollapsed" class="text-sm font-bold tracking-tight">{{ t('route.asset-management') }}</span>
          </RouterLink>


          <RouterLink to="/tunnels" class="nav-link" active-class="active">
            <span class="select-none material-symbols-outlined shrink-0">cloud_sync</span>
            <span v-if="!isCollapsed" class="text-sm font-bold tracking-tight">{{ t('route.cloudflare-tunnels') }}</span>
          </RouterLink>
          <RouterLink to="/users" class="nav-link" active-class="active">
            <span class="select-none material-symbols-outlined shrink-0">people</span>
            <span v-if="!isCollapsed" class="text-sm font-bold tracking-tight">{{ t('route.User-Management') }}</span>
          </RouterLink>
          <RouterLink to="/logs" class="nav-link" active-class="active">
            <span class="select-none material-symbols-outlined shrink-0">history_edu</span>
            <span v-if="!isCollapsed" class="text-sm font-bold tracking-tight">{{ t('route.Audit-Logs') }}</span>
          </RouterLink>
          <RouterLink to="/provisioning" class="nav-link" active-class="active">
            <span class="select-none material-symbols-outlined shrink-0">settings_input_component</span>
            <span v-if="!isCollapsed" class="text-sm font-bold tracking-tight">{{ t('route.Provisioning') }}</span>
          </RouterLink>

          <RouterLink to="/vault" class="nav-link" active-class="active">
            <span class="select-none material-symbols-outlined shrink-0">enhanced_encryption</span>
            <span v-if="!isCollapsed" class="text-sm font-bold tracking-tight">{{ t('route.vault') }}</span>
          </RouterLink>          
        </nav>
      </div>

      <div class="p-6"></div>
    </aside>

    <div :style="{ marginLeft: sidebarWidth + 'px' }" class="flex-1 flex flex-col min-w-0 transition-none">
      
      <header 
      @dblclick="scrollToTop"
  class="select-none h-20 bg-white/80 dark:bg-slate-900/80 backdrop-blur-xl border-b border-slate-300 dark:border-slate-800 flex justify-between items-center px-8 sticky top-0 z-40"
>
  <div class="flex items-center gap-2 text-slate-500 dark:text-slate-400 font-bold text-xs uppercase tracking-widest">
    <span>{{ t('home') }}</span>
    <span class="select-none material-symbols-outlined text-sm">chevron_right</span>
    <span class="text-primary dark:text-blue-400">{{ $route.name ? t(String($route.name)) : '' }}</span>
  </div>
  
  <div class="hidden group-hover:block absolute bottom-[-20px] left-1/2 -translate-x-1/2 text-[10px] text-slate-400">
    {{ t('double_click') }}
  </div>
        
        <div class="flex items-center gap-4">


          <div class="relative">
            <div v-if="isLangMenuOpen" @click="isLangMenuOpen = false" class="fixed inset-0 z-40 cursor-default"></div>

            <button 
              @click="isLangMenuOpen = !isLangMenuOpen"
              class="relative z-50 flex items-center gap-2 p-2.5 rounded-xl bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 transition-colors text-slate-700 dark:text-slate-200"
              title="Change Language"
            >
              <span class="select-none material-symbols-outlined text-[20px]">language</span>
              <span class="text-xs font-black uppercase tracking-wider w-5 text-left">{{ currentLang?.code }}</span>
              <span class="select-none material-symbols-outlined text-[16px] transition-transform duration-200" :class="isLangMenuOpen ? 'rotate-180' : ''">expand_more</span>
            </button>

            <transition name="fade">
              <div 
                v-if="isLangMenuOpen" 
                class="absolute right-0 mt-3 w-48 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-xl shadow-2xl z-50 overflow-hidden"
              >
                <div class="py-2 flex flex-col">
                  <button 
                    v-for="lang in languages" 
                    :key="lang.code"
                    @click="selectLanguage(lang)"
                    class="flex items-center justify-between px-4 py-2.5 text-sm font-bold transition-all hover:bg-slate-50 dark:hover:bg-slate-800/50"
                    :class="currentLang?.code === lang.code ? 'text-primary bg-primary/5 dark:bg-primary/10' : 'text-slate-600 dark:text-slate-400'"
                  >
                    <span>{{ lang.name }}</span>
                    <span v-if="currentLang?.code === lang.code" class="select-none material-symbols-outlined text-[18px]">check</span>
                  </button>
                </div>
              </div>
            </transition>
          </div>
          <button 
            @click="isLogoutModalOpen = true"
            class="flex items-center gap-3 pl-4 border-l border-slate-300 dark:border-slate-800 group"
          >
            <div class="text-right hidden sm:block">
              <p class="text-sm font-black text-slate-900 dark:text-white group-hover:text-primary transition-colors uppercase truncate max-w-[150px]">
                {{ userProfile.display_name || userProfile.github_username }}
              </p>

              <p class="text-[10px] font-bold text-emerald-600 dark:text-emerald-400 uppercase tracking-tighter flex items-center justify-end gap-1">
                <span>{{ userProfile.github_username }}</span>
                
                <span class="mx-0.5 opacity-40">•</span>
                
                <span class="opacity-90">{{ userProfile.role }}</span>
              </p>
            </div>
            <div class="w-11 h-11 rounded-full bg-slate-200 dark:bg-slate-800 ring-2 ring-primary/20 overflow-hidden">
              <img :src="userProfile.avatar_url || 'https://api.dicebear.com/7.x/avataaars/svg?seed=Admin'" alt="Avatar" />
            </div>
          </button>
        </div>
      </header>

      <main class="p-8">
        <RouterView />
      </main>
    </div>

    <!-- <div class="fixed bottom-8 right-8 flex flex-col gap-4 z-50">
      <button @click="toggleTheme" class="fab-secondary" title="Switch Theme">
        <span class="select-none material-symbols-outlined text-2xl">{{ isDark ? 'light_mode' : 'dark_mode' }}</span>
      </button>
      <button class="fab-primary" title="Quick Provision">
        <span class="select-none material-symbols-outlined text-2xl">bolt</span>
      </button>
    </div> -->
      <div ref="dockRef" class="fixed bottom-8 right-8 z-[100] pointer-events-auto">
        <div class="relative flex items-end justify-end">
          <BoltMenu @menu-toggle="handleBoltMenuToggle" />
        </div>
      </div>

    <Transition name="fade">
      <div 
        v-if="isLogoutModalOpen" 
        @click.self="isLogoutModalOpen = false"
        class="fixed inset-0 z-[100] flex items-center justify-center p-6 bg-slate-950/80 backdrop-blur-md"
      >
        <div class="bg-white dark:bg-slate-900 w-full max-w-sm rounded-2xl p-8 ambient-shadow border border-slate-200 dark:border-white/10 text-center">
          <div class="w-20 h-20 bg-red-50 dark:bg-red-950/30 rounded-full flex items-center justify-center mb-6 mx-auto">
            <span class="select-none material-symbols-outlined text-red-600 text-4xl">logout</span>
          </div>
          <h3 class="text-2xl font-black text-slate-900 dark:text-white mb-2">{{ t('logout_title') }}</h3>
          <p class="text-sm text-slate-600 dark:text-slate-400 font-medium mb-8 leading-relaxed">
            {{ t('logout_desc') }}
          </p>
          <div class="flex gap-4">
            <button 
              @click="isLogoutModalOpen = false" 
              class="flex-1 py-4 text-sm font-bold text-slate-500 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800 rounded-xl transition-colors"
            >
              {{ t('btn_back') }}
            </button>
            <button 
            @click="handleLogout"
            class="flex-1 py-4 bg-red-600 hover:bg-red-700 text-white rounded-xl text-sm font-bold ambient-shadow transition-all">
              {{ t('btn_logout') }}
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
/* Kontras Tinggi untuk Nav Link */
.nav-link {
  @apply flex items-center gap-4 px-4 py-3.5 rounded-xl text-slate-700 dark:text-slate-200 transition-all duration-200 overflow-hidden;
}
.nav-link.active {
  @apply bg-primary text-white shadow-xl shadow-primary/30;
}
.nav-link:not(.active):hover {
  @apply bg-slate-100 dark:bg-slate-800 text-primary dark:text-blue-400;
}

/* FAB Kontras Tinggi */
.fab-primary {
  @apply w-16 h-16 bg-primary text-white rounded-full shadow-2xl flex items-center justify-center hover:scale-110 active:scale-95 transition-all;
}
.fab-secondary {
  @apply w-14 h-14 bg-white dark:bg-slate-800 text-slate-900 dark:text-yellow-400 rounded-full shadow-xl flex items-center justify-center hover:scale-110 active:scale-95 border border-slate-200 dark:border-slate-700 transition-all;
}

.ambient-shadow {
  box-shadow: 0 30px 60px -12px rgba(0, 0, 0, 0.4);
}

/* Animations */
.fade-enter-active, .fade-leave-active { transition: all 0.3s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; transform: scale(0.95); }


</style>