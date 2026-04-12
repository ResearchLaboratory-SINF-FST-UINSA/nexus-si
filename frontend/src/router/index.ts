import { createRouter, createWebHistory } from 'vue-router'
import LoginView from '../views/LoginView.vue' // Import halaman login kamu
import MainLayout from '../layout/MainLayout.vue' // Import layout utama kamu
import CloudflareView from '../views/CloudflareView.vue' // Import halaman Cloudflare kamu
import UserManagement from '../views/UserManagement.vue' // Import halaman User Management kamu
import AuditLogsView from '../views/AuditLogsView.vue' // Import halaman Audit Logs kamu
import AssetView from '../views/AssetManagerView.vue' // Import halaman Asset Management kamu
import AuthCallback from '../views/AuthCallback.vue' // Import halaman Auth Callback kamu
import MonitoringView from '@/views/MonitoringView.vue' // Import halaman Monitoring kamu
import ProvisioningView from '@/views/ProvisioningView.vue'

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    {
      path: '/:pathMatch(.*)*',
      name: 'NotFound',
      component: () => import('../views/NotFoundView.vue')
    },
    {
      path: '/login-success',
      name: 'auth-callback',
      component: () => import('@/views/AuthCallback.vue')
    },
    {
      path: '/login',
      name: 'login',
      component: LoginView // Halaman login berdiri sendiri (Tanpa Sidebar)
    },
    {
      path: '/',
      component: MainLayout, // Pembungkus utama (Sidebar & Topbar)
      children: [
        {
          path: '', // Ini akan jadi localhost:5173/
          name: 'asset-management',
          component: AssetView
        },
        {
          path: 'tunnels', // Ini akan jadi localhost:5173/
          name: 'cloudflare-tunnels',
          component: CloudflareView
        },
        {
          path: 'users', // Ini akan jadi localhost:5173/
          name: 'User-Management',
          component: UserManagement
        },
        {
          path: 'logs', // Ini akan jadi localhost:5173/
          name: 'Audit-Logs',
          component: AuditLogsView
        },
        {
          path: 'monitoring', // Ini akan jadi localhost:5173/
          name: 'Monitoring',
          component: MonitoringView
        },
        {
          path: 'provisioning', // Ini akan jadi localhost:5173/
          name: 'Provisioning',
          component: ProvisioningView
        }
      //   {
      //     path: 'assets', // Ini akan jadi localhost:5173/assets
      //     name: 'assets',
      //     component: () => import('@/views/AssetView.vue')
      //   }
      ]
    }
  ]
})

export default router