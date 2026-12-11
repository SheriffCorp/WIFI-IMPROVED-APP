import axios from 'axios'

const api = axios.create({ baseURL: '/api/v1' })

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('wifi_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 && !err.config?.url?.includes('/auth/login')) {
      localStorage.removeItem('wifi_token')
      localStorage.removeItem('wifi_user')
      window.dispatchEvent(new Event('auth-logout'))
    }
    if (err.response?.status === 402) {
      window.dispatchEvent(new CustomEvent('subscription-expired', { detail: err.response?.data?.detail }))
    }
    return Promise.reject(err)
  }
)

export const authApi = {
  login: (username, password) => api.post('/auth/login', { username, password }).then(r => r.data),
  register: (data) => api.post('/auth/register', data).then(r => r.data),
  verifyOtp: (email, otp) => api.post('/auth/verify-otp', { email, otp }).then(r => r.data),
  verifyEmail: (token) => api.get('/auth/verify-email', { params: { token } }).then(r => r.data),
  resendVerification: (email) => api.post('/auth/resend-verification', { email }).then(r => r.data),
  forgotPassword: (email) => api.post('/auth/forgot-password', { email }).then(r => r.data),
  resetPassword: (token, new_password) => api.post('/auth/reset-password', { token, new_password }).then(r => r.data),
  me: () => api.get('/auth/me').then(r => r.data),
  changePassword: (current_password, new_password) =>
    api.post('/auth/change-password', { current_password, new_password }).then(r => r.data),
  listUsers: () => api.get('/auth/users').then(r => r.data),
  createUser: (data) => api.post('/auth/users', data).then(r => r.data),
  updateUser: (id, data) => api.patch(`/auth/users/${id}`, data).then(r => r.data),
  deleteUser: (id) => api.delete(`/auth/users/${id}`),
}

export const adminApi = {
  overview: () => api.get('/admin/overview').then(r => r.data),
  tenants: () => api.get('/admin/tenants').then(r => r.data),
  renewTenant: (orgId, data) => api.post(`/admin/tenants/${orgId}/renew`, data).then(r => r.data),
  updateTenant: (orgId, data) => api.patch(`/admin/tenants/${orgId}`, data).then(r => r.data),
  payments: () => api.get('/admin/payments').then(r => r.data),
}

export const siteApi = {
  list: () => api.get('/sites/').then(r => r.data),
  get: (id) => api.get(`/sites/${id}`).then(r => r.data),
  create: (data) => api.post('/sites/', data).then(r => r.data),
  update: (id, data) => api.patch(`/sites/${id}`, data).then(r => r.data),
  delete: (id) => api.delete(`/sites/${id}`),
  generateAgentToken: (id) => api.post(`/sites/${id}/agent-token`).then(r => r.data),
  downloadAgentScript: (id) => api.get(`/agent/script/${id}`, { responseType: 'blob' }).then(r => r.data),
}

export const auditApi = {
  list: (limit = 150) => api.get('/audit/', { params: { limit } }).then(r => r.data),
}

export const settingsApi = {
  getPublic: () => api.get('/settings/public').then(r => r.data),
  getMyBrand: () => api.get('/settings/my-brand').then(r => r.data),
  get: () => api.get('/settings/').then(r => r.data),
  update: (data) => api.patch('/settings/', data).then(r => r.data),
  testTelegram: () => api.post('/settings/test-telegram').then(r => r.data),
  testChannel: (channel) => api.post(`/settings/test-channel/${channel}`).then(r => r.data),
}

export const routerApi = {
  list: (params) => api.get('/routers/', { params }).then(r => r.data),
  get: (id) => api.get(`/routers/${id}`).then(r => r.data),
  create: (data) => api.post('/routers/', data).then(r => r.data),
  update: (id, data) => api.patch(`/routers/${id}`, data).then(r => r.data),
  delete: (id) => api.delete(`/routers/${id}`),
  stats: (site_id) => api.get('/routers/stats', { params: site_id ? { site_id } : {} }).then(r => r.data),
  geojson: (site_id) => api.get('/routers/geojson', { params: site_id ? { site_id } : {} }).then(r => r.data),
  blastRadius: (id) => api.get(`/routers/${id}/blast-radius`).then(r => r.data),
  uptime: (id, limit = 60) => api.get(`/routers/${id}/uptime`, { params: { limit } }).then(r => r.data),
  pingNow: (id) => api.post(`/routers/${id}/ping-now`).then(r => r.data),
  listMaintenance: (id) => api.get(`/routers/${id}/maintenance`).then(r => r.data),
  addMaintenance: (id, data) => api.post(`/routers/${id}/maintenance`, data).then(r => r.data),
  reportsSummary: (site_id) => api.get('/routers/reports/summary', { params: site_id ? { site_id } : {} }).then(r => r.data),
  uploadPhoto: (id, file) => {
    const fd = new FormData()
    fd.append('file', file)
    return api.post(`/routers/${id}/photo`, fd, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }).then(r => r.data)
  },
  importCsv: (site_id, file) => {
    const fd = new FormData()
    fd.append('site_id', String(site_id))
    fd.append('file', file)
    return api.post('/routers/import-csv', fd, {
      headers: { 'Content-Type': 'multipart/form-data' }
    }).then(r => r.data)
  },
  exportCsv: (site_id) =>
    api.get('/routers/export/csv', { params: site_id ? { site_id } : {}, responseType: 'blob' }).then(r => r.data),
  exportKml: (site_id) =>
    api.get('/routers/export/kml', { params: site_id ? { site_id } : {}, responseType: 'blob' }).then(r => r.data),
}

export const mikrotikApi = {
  parse: (arp_dump, dhcp_dump) =>
    api.post('/mikrotik/parse', { arp_dump, dhcp_dump }).then(r => r.data),
  syncLive: (site_id) =>
    api.post(`/mikrotik/sync/${site_id}`).then(r => r.data),
  reconcileIps: (site_id, records) =>
    api.post(`/mikrotik/reconcile-ips/${site_id}`, { records }).then(r => r.data),
  health: (site_id) =>
    api.get(`/mikrotik/health/${site_id}`).then(r => r.data),
}
