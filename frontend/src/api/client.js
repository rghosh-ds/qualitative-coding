import axios from 'axios'
import { useAuthStore } from '../stores/auth'
import { router } from '../router'

export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL,
})

api.interceptors.request.use(async (config) => {
  const auth = useAuthStore()
  await auth.whenReady()
  if (auth.idToken) {
    config.headers = config.headers || {}
    config.headers.Authorization = `Bearer ${auth.idToken}`
  }
  return config
})

api.interceptors.response.use(
  (r) => r,
  async (error) => {
    if (error?.response?.status === 401) {
      const auth = useAuthStore()
      await auth.signOut()
      router.push('/login')
    }
    return Promise.reject(error)
  }
)

