// src/i18n.ts
import { createI18n } from 'vue-i18n'

const messages = {
  en: {
    route:{
        home: 'Home', Monitoring: 'Monitoring', 'asset-management': 'Asset Manager',
        'cloudflare-tunnels': 'Tunnels', 'User-Management': 'User Management', 'Audit-Logs': 'Audit Logs',
        Provisioning: 'Provisioning', vault: 'Vault',
},
    home: 'Home', Monitoring: 'Monitoring', 'asset-management': 'Asset Manager',
    'cloudflare-tunnels': 'Tunnels', 'User-Management': 'User Management', 'Audit-Logs': 'Audit Logs',
    Provisioning: 'Provisioning', vault: 'Vault',
    logout_title: 'End Session?', logout_desc: 'You will be logged out from the Nexus-SI dashboard. Make sure all your work is saved.',
    btn_back: 'Back', btn_logout: 'Yes, Logout', double_click: 'Double click to scroll top'
  },
  id: {
    route:{
        home: 'Beranda', Monitoring: 'Pemantauan', 'asset-management': 'Manajemen Aset',
        'cloudflare-tunnels': 'Terowongan', 'User-Management': 'Manajemen Pengguna', 'Audit-Logs': 'Log Audit',
        Provisioning: 'Penyediaan', vault: 'Brankas',  
    },
    home: 'Beranda', Monitoring: 'Pemantauan', 'asset-management': 'Manajemen Aset',
    'cloudflare-tunnels': 'Terowongan', 'User-Management': 'Manajemen Pengguna', 'Audit-Logs': 'Log Audit',
    Provisioning: 'Penyediaan', vault: 'Brankas',
    logout_title: 'Akhiri Sesi?', logout_desc: 'Anda akan keluar dari dashboard Nexus-SI. Pastikan semua pekerjaan telah disimpan.',
    btn_back: 'Kembali', btn_logout: 'Ya, Keluar', double_click: 'Klik ganda ke atas'
  },
  ar: {
    route:{
        home: 'الرئيسية', Monitoring: 'مراقبة', 'asset-management': 'مدير الأصول',
        'cloudflare-tunnels': 'أنفاق', 'User-Management': 'المستخدمين', 'Audit-Logs': 'سجلات التدقيق',
        Provisioning: 'التزويد', vault: 'القبو',
    },
    home: 'الرئيسية', Monitoring: 'مراقبة', 'asset-management': 'مدير الأصول',
    'cloudflare-tunnels': 'أنفاق', 'User-Management': 'المستخدمين', 'Audit-Logs': 'سجلات التدقيق',
    Provisioning: 'التزويد', vault: 'القبو',
    logout_title: 'إنهاء الجلسة؟', logout_desc: 'سيتم تسجيل خروجك من لوحة تحكم Nexus-SI. تأكد من حفظ جميع أعمالك.',
    btn_back: 'رجوع', btn_logout: 'نعم، خروج', double_click: 'انقر نقرًا مزدوجًا للتمرير لأعلى'
  },
  af: {
    route:{
        home: 'کور', Monitoring: 'څارنه', 'asset-management': 'د شتمنیو مدیر',
        'cloudflare-tunnels': 'تونلونه', 'User-Management': 'کاروونکي', 'Audit-Logs': 'د پلټنې لاګونه',
        Provisioning: 'چمتو کول', vault: 'خزانه',
    },
    home: 'کور', Monitoring: 'څارنه', 'asset-management': 'د شتمنیو مدیر',
    'cloudflare-tunnels': 'تونلونه', 'User-Management': 'کاروونکي', 'Audit-Logs': 'د پلټنې لاګونه',
    Provisioning: 'چمتو کول', vault: 'خزانه',
    logout_title: 'وتل؟', logout_desc: 'تاسو به له سیسټم څخه ووځئ. ډاډ ترلاسه کړئ چې خپل کار مو خوندي کړی دی.',
    btn_back: 'شاته', btn_logout: 'هو، ووځه', double_click: 'پورته تګ لپاره دوه ځله کلیک وکړئ'
  }
}

// Ambil bahasa terakhir dari localStorage jika ada, kalau tidak pakai bahasa Inggris
const savedLanguage = localStorage.getItem('language') || 'en'

export const i18n = createI18n({
  legacy: false, // Wajib false untuk menggunakan <script setup> (Composition API)
  locale: savedLanguage, // Bahasa default
  fallbackLocale: 'en', // Jika terjemahan tidak ditemukan, kembali ke bahasa Inggris
  messages,
})