import { create } from 'zustand'
import { routerApi, siteApi } from '../services/api'

export const useRouterStore = create((set, get) => ({
  sites: [],
  activeSiteId: null, // null = All Sites
  routers: [],
  stats: null,
  loading: false,
  error: null,
  filters: { search: '', building: '', power_source: '', status: '' },

  setActiveSite: (siteId) => {
    set({ activeSiteId: siteId ? Number(siteId) : null })
    get().fetchRouters()
    get().fetchStats()
  },

  setFilter: (key, value) =>
    set(s => ({ filters: { ...s.filters, [key]: value } })),

  fetchSites: async () => {
    try {
      const sites = await siteApi.list()
      set({ sites })
    } catch (e) {
      set({ error: e.response?.data?.detail || e.message })
    }
  },

  addSite: async (payload) => {
    const site = await siteApi.create(payload)
    set(s => ({ sites: [...s.sites, site] }))
    return site
  },

  updateSite: async (id, payload) => {
    const site = await siteApi.update(id, payload)
    set(s => ({ sites: s.sites.map(x => x.id === id ? site : x) }))
    return site
  },

  deleteSite: async (id) => {
    await siteApi.delete(id)
    set(s => ({
      sites: s.sites.filter(x => x.id !== id),
      activeSiteId: s.activeSiteId === id ? null : s.activeSiteId,
    }))
    get().fetchRouters()
    get().fetchStats()
  },

  fetchRouters: async () => {
    set({ loading: true, error: null })
    try {
      const { filters, activeSiteId } = get()
      const params = Object.fromEntries(
        Object.entries(filters).filter(([, v]) => v !== '')
      )
      if (activeSiteId !== null) params.site_id = activeSiteId
      const data = await routerApi.list(params)
      set({ routers: data, loading: false })
    } catch (e) {
      set({ error: e.message, loading: false })
    }
  },

  fetchStats: async () => {
    try {
      const { activeSiteId } = get()
      const data = await routerApi.stats(activeSiteId)
      set({ stats: data })
    } catch (e) {
      set({ error: e.response?.data?.detail || e.message })
    }
  },

  addRouter: async (payload) => {
    const r = await routerApi.create(payload)
    set(s => ({ routers: [r, ...s.routers] }))
    get().fetchSites()
    return r
  },

  updateRouter: async (id, payload) => {
    const r = await routerApi.update(id, payload)
    set(s => ({ routers: s.routers.map(x => x.id === id ? r : x) }))
    get().fetchSites()
    return r
  },

  deleteRouter: async (id) => {
    await routerApi.delete(id)
    set(s => ({ routers: s.routers.filter(x => x.id !== id) }))
    get().fetchSites()
  },

  reset: () => set({
    sites: [],
    activeSiteId: null,
    routers: [],
    stats: null,
    loading: false,
    error: null,
    filters: { search: '', building: '', power_source: '', status: '' },
  }),

  clearError: () => set({ error: null }),
}))
