import { create } from 'zustand'
import { authApi } from '../services/api'
import { useRouterStore } from './routerStore'

const savedUser = (() => {
  try {
    return JSON.parse(localStorage.getItem('wifi_user') || 'null')
  } catch {
    return null
  }
})()

export const useAuthStore = create((set) => ({
  token: localStorage.getItem('wifi_token') || null,
  user: savedUser,
  loading: false,
  error: null,

  login: async (username, password) => {
    set({ loading: true, error: null })
    try {
      const data = await authApi.login(username, password)
      localStorage.setItem('wifi_token', data.access_token)
      localStorage.setItem('wifi_user', JSON.stringify(data.user))
      set({ token: data.access_token, user: data.user, loading: false })
      return true
    } catch (err) {
      set({ error: err.response?.data?.detail || 'Login failed', loading: false })
      return false
    }
  },

  setSession: (token, user) => {
    localStorage.setItem('wifi_token', token)
    localStorage.setItem('wifi_user', JSON.stringify(user))
    set({ token, user })
  },

  logout: () => {
    localStorage.removeItem('wifi_token')
    localStorage.removeItem('wifi_user')
    useRouterStore.getState().reset()
    set({ token: null, user: null })
  },

  refreshMe: async () => {
    try {
      const user = await authApi.me()
      localStorage.setItem('wifi_user', JSON.stringify(user))
      set({ user })
    } catch {
      localStorage.removeItem('wifi_token')
      localStorage.removeItem('wifi_user')
      set({ token: null, user: null })
    }
  },
}))
