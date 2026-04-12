import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1',
})

export const getTunnels = () => api.get('/cloudflare/tunnels')
export const createTunnel = (data: any) => api.post('/cloudflare/tunnels', data)