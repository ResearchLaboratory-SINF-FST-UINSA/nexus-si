// stores/cacheStore.ts
import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useCacheStore = defineStore('cache', () => {
  const cache = ref<Record<string, { data: any, timestamp: number }>>({})
  const CACHE_TIMEOUT = 10 * 60 * 1000 // 10 menit dalam milidetik

  const setCache = (key: string, data: any) => {
    cache.value[key] = {
      data: data,
      timestamp: Date.now()
    }
  }

  const getCache = (key: string) => {
    const item = cache.value[key]
    if (!item) return null
    
    // Cek apakah sudah expired (10 menit)
    if (Date.now() - item.timestamp > CACHE_TIMEOUT) {
      delete cache.value[key] // Hapus jika sudah basi
      return null
    }
    return item.data
  }

  return { setCache, getCache }
})