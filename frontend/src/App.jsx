import { Routes, Route, NavLink, Navigate, useNavigate } from 'react-router-dom'
import {
  Wifi, LayoutDashboard, Map, Radio, Wrench, Globe, Crown, History, Search,
  Users as UsersIcon, LogOut, Key, Menu, X, GitBranch, FileBarChart, Sliders, AlertTriangle
} from 'lucide-react'
import { lazy, Suspense, useEffect, useState } from 'react'
import { useRouterStore } from './store/routerStore'
import { useAuthStore } from './store/authStore'
import { authApi, settingsApi } from './services/api'
const Dashboard = lazy(() => import('./pages/Dashboard'))
const Inventory = lazy(() => import('./pages/Inventory'))
const MapView = lazy(() => import('./pages/MapView'))
const Monitor = lazy(() => import('./pages/Monitor'))
const MikroTik = lazy(() => import('./pages/MikroTik'))
const Sites = lazy(() => import('./pages/Sites'))
const Users = lazy(() => import('./pages/Users'))
const Login = lazy(() => import('./pages/Login'))
const Register = lazy(() => import('./pages/Register'))
const VerifyEmail = lazy(() => import('./pages/VerifyEmail'))
const ForgotPassword = lazy(() => import('./pages/ForgotPassword'))
const ResetPassword = lazy(() => import('./pages/ResetPassword'))
const SuperAdmin = lazy(() => import('./pages/SuperAdmin'))
const RouterDetail = lazy(() => import('./pages/RouterDetail'))
const Topology = lazy(() => import('./pages/Topology'))
const Reports = lazy(() => import('./pages/Reports'))
const Settings = lazy(() => import('./pages/Settings'))
const AuditLog = lazy(() => import('./pages/AuditLog'))

const PageLoader = () => (
  <div className="min-h-[40vh] flex items-center justify-center text-sm text-slate-400">
    Loading…
  </div>
)

export default function App() {
  const [sidebarOpen, setSidebarOpen] = useState(false)
  const [showPwModal, setShowPwModal] = useState(false)
  const [pwForm, setPwForm] = useState({ current: '', next: '' })
  const [pwMsg, setPwMsg] = useState(null)
  const [brandName, setBrandName] = useState('Wi-Fi Manager')
  const [subExpiredMsg, setSubExpiredMsg] = useState(null)
  const [showCmd, setShowCmd] = useState(false)
  const [cmdQuery, setCmdQuery] = useState('')
  const navigate = useNavigate()

  const { sites, routers, activeSiteId, setActiveSite, fetchSites, error: routerError, clearError } = useRouterStore()
  const { token, user, logout, refreshMe } = useAuthStore()

  const loadBrand = () => {
    const fn = token ? settingsApi.getMyBrand : settingsApi.getPublic
    fn().then(d => {
      if (d?.brand_name) setBrandName(d.brand_name)
    }).catch(() => {})
  }

  useEffect(() => {
    const onLogout = () => { setSubExpiredMsg(null); logout() }
    const onExpired = (e) => setSubExpiredMsg(e.detail || 'Subscription expired. Contact support to renew.')
    const onKey = (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        setCmdQuery('')
        setShowCmd(s => !s)
      }
      if (e.key === 'Escape') setShowCmd(false)
    }
    window.addEventListener('auth-logout', onLogout)
    window.addEventListener('subscription-expired', onExpired)
    window.addEventListener('brand-updated', loadBrand)
    window.addEventListener('keydown', onKey)
    return () => {
      window.removeEventListener('auth-logout', onLogout)
      window.removeEventListener('subscription-expired', onExpired)
      window.removeEventListener('brand-updated', loadBrand)
      window.removeEventListener('keydown', onKey)
    }
  }, [token])

  useEffect(() => {
    loadBrand()
    if (token) {
      refreshMe()
      fetchSites()
    }
  }, [token])

  const handlePasswordChange = async (e) => {
    e.preventDefault()
    setPwMsg(null)
    try {
      const res = await authApi.changePassword(pwForm.current, pwForm.next)
      if (res?.access_token && res?.user) {
        useAuthStore.getState().setSession(res.access_token, res.user)
      } else {
        await refreshMe()
      }
      setPwMsg({ ok: true, text: 'Password updated successfully.' })
      setPwForm({ current: '', next: '' })
    } catch (err) {
      setPwMsg({ ok: false, text: err.response?.data?.detail || err.message })
    }
  }

  if (!token) {
    return (
      <Suspense fallback={<PageLoader />}>
        <Routes>
          <Route path="/register"        element={<Register />} />
          <Route path="/verify-email"    element={<VerifyEmail />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password"  element={<ResetPassword />} />
          <Route path="/login"           element={<Login />} />
          <Route path="*"                element={<Login />} />
        </Routes>
      </Suspense>
    )
  }

  if (subExpiredMsg && user?.role !== 'SUPER_ADMIN') {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
        <div className="card max-w-md w-full p-6 text-center space-y-4 border-amber-700/60">
          <AlertTriangle size={36} className="mx-auto text-amber-400" />
          <h1 className="text-lg font-bold">Subscription Inactive</h1>
          <p className="text-sm text-slate-300">{subExpiredMsg}</p>
          <button onClick={() => { setSubExpiredMsg(null); logout() }} className="btn-secondary text-xs">
            Sign Out
          </button>
        </div>
      </div>
    )
  }

  const isAdmin = user?.role === 'ADMIN' || user?.role === 'SUPER_ADMIN'
  const navItems = [
    ...(user?.role === 'SUPER_ADMIN' ? [{ to: '/admin', label: 'Super-Admin', icon: Crown }] : []),
    { to: '/',          label: 'Dashboard', icon: LayoutDashboard },
    { to: '/sites',     label: 'Sites',     icon: Globe },
    { to: '/inventory', label: 'Inventory', icon: Wifi },
    { to: '/topology',  label: 'Topology',  icon: GitBranch },
    { to: '/map',       label: 'Map',       icon: Map },
    { to: '/monitor',   label: 'Monitor',   icon: Radio },
    { to: '/reports',   label: 'Reports',   icon: FileBarChart },
    ...(user?.role !== 'VIEWER' ? [{ to: '/mikrotik', label: 'MikroTik', icon: Wrench }] : []),
    ...(isAdmin ? [
      { to: '/users',    label: 'Users',        icon: UsersIcon },
      { to: '/audit',    label: 'Activity Log', icon: History },
      { to: '/settings', label: 'Settings',     icon: Sliders },
    ] : []),
  ]

  const matchedRouters = cmdQuery.trim()
    ? routers.filter(r =>
        `${r.tag_id} ${r.router_name} ${r.management_ip || ''} ${r.building || ''}`
          .toLowerCase()
          .includes(cmdQuery.trim().toLowerCase())
      ).slice(0, 8)
    : routers.slice(0, 5)

  return (
    <div className="flex h-screen overflow-hidden">
      <aside className={`
        fixed inset-y-0 left-0 z-50 w-60 bg-slate-900 border-r border-slate-800
        flex flex-col transition-transform duration-200
        ${sidebarOpen ? 'translate-x-0' : '-translate-x-full'}
        md:relative md:translate-x-0
        print:hidden
      `}>
        <div className="flex items-center gap-3 px-5 py-5 border-b border-slate-800">
          <div className="bg-sky-600 p-2 rounded-lg shrink-0"><Wifi size={18} /></div>
          <div className="min-w-0">
            <div className="text-sm font-bold leading-tight truncate">{brandName}</div>
            <div className="text-[10px] text-slate-500">
              {user?.organization ? `${user.organization.plan} Plan` : 'Multi-Site Ops'}
            </div>
          </div>
          <button className="ml-auto md:hidden" onClick={() => setSidebarOpen(false)}>
            <X size={18} className="text-slate-400" />
          </button>
        </div>

        <div className="px-3 pt-3 space-y-2 pb-2 border-b border-slate-800/80">
          <button onClick={() => { setCmdQuery(''); setShowCmd(true) }}
            className="w-full flex items-center justify-between bg-slate-800/80 hover:bg-slate-800 border border-slate-700 rounded-lg px-2.5 py-1.5 text-xs text-slate-400">
            <span className="flex items-center gap-1.5"><Search size={12} /> Quick Search…</span>
            <kbd className="text-[10px] bg-slate-900 px-1.5 py-0.5 rounded">Ctrl+K</kbd>
          </button>
          <div>
            <label className="block text-[10px] uppercase tracking-wider text-slate-500 mb-1 px-1">
              Active Site
            </label>
            <select
              className="input text-xs py-1.5"
              value={activeSiteId ?? ''}
              onChange={(e) => setActiveSite(e.target.value || null)}
            >
              <option value="">All Sites ({sites.length})</option>
              {sites.map(s => (
                <option key={s.id} value={s.id}>
                  {s.code} · {s.name} ({s.router_count})
                </option>
              ))}
            </select>
          </div>
        </div>

        <nav className="flex-1 px-3 py-3 space-y-1 overflow-y-auto">
          {navItems.map(({ to, label, icon: Icon }) => (
            <NavLink key={to} to={to} end={to === '/'} onClick={() => setSidebarOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-colors
                 ${isActive
                   ? 'bg-sky-600/20 text-sky-400 ring-1 ring-sky-500/30'
                   : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800'}`
              }>
              <Icon size={16} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="px-4 py-3 border-t border-slate-800 flex items-center justify-between gap-2">
          <div className="min-w-0">
            <div className="text-xs font-semibold truncate">{user?.username}</div>
            <div className="text-[10px] text-sky-400">{user?.role}</div>
          </div>
          <div className="flex items-center gap-1">
            <button onClick={() => { setPwMsg(null); setShowPwModal(true) }} title="Change password"
              className="text-slate-400 hover:text-sky-400 p-1.5 rounded">
              <Key size={14} />
            </button>
            <button onClick={logout} title="Sign out" className="text-slate-400 hover:text-red-400 p-1.5 rounded">
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>

      {sidebarOpen && (
        <div className="fixed inset-0 z-40 bg-black/60 md:hidden print:hidden"
          onClick={() => setSidebarOpen(false)} />
      )}

      <div className="flex-1 flex flex-col overflow-hidden">
        <header className="md:hidden flex items-center gap-3 px-4 py-3 bg-slate-900 border-b border-slate-800 print:hidden">
          <button onClick={() => setSidebarOpen(true)}><Menu size={20} /></button>
          <span className="font-semibold text-sm truncate">{brandName}</span>
        </header>

        {user?.must_change_password && (
          <div className="bg-amber-950/60 border-b border-amber-700/60 px-4 py-2 text-xs text-amber-200 flex items-center justify-between gap-2 print:hidden">
            <span className="flex items-center gap-2">
              <AlertTriangle size={14} className="text-amber-400 shrink-0" />
              Your password must be changed before continuing.
            </span>
            <button onClick={() => { setPwMsg(null); setShowPwModal(true) }}
              className="bg-amber-600 hover:bg-amber-500 text-white px-2.5 py-1 rounded text-[11px] font-semibold">
              Change Now
            </button>
          </div>
        )}

        <main className="flex-1 overflow-y-auto">
          {routerError && (
            <div className="mx-4 mt-4 flex items-center justify-between gap-3 rounded-lg border border-red-800 bg-red-950/60 px-4 py-3 text-xs text-red-200">
              <span>{routerError}</span>
              <button onClick={clearError} className="font-semibold text-red-300 hover:text-white">Dismiss</button>
            </div>
          )}
          <Suspense fallback={<PageLoader />}>
            <Routes>
              <Route path="/"            element={<Dashboard />} />
              <Route path="/admin"       element={<SuperAdmin />} />
              <Route path="/sites"       element={<Sites />} />
              <Route path="/inventory"   element={<Inventory />} />
              <Route path="/routers/:id" element={<RouterDetail />} />
              <Route path="/topology"    element={<Topology />} />
              <Route path="/map"         element={<MapView />} />
              <Route path="/monitor"     element={<Monitor />} />
              <Route path="/reports"     element={<Reports />} />
              <Route path="/mikrotik"    element={<MikroTik />} />
              <Route path="/users"       element={<Users />} />
              <Route path="/audit"       element={<AuditLog />} />
              <Route path="/settings"    element={<Settings />} />
              <Route path="*"            element={<Navigate to="/" replace />} />
            </Routes>
          </Suspense>
        </main>
      </div>

      {/* Ctrl+K Command Palette */}
      {showCmd && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-start justify-center pt-20 p-4"
          onClick={e => { if (e.target === e.currentTarget) setShowCmd(false) }}>
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-lg overflow-hidden shadow-2xl">
            <div className="flex items-center gap-2 px-4 py-3 border-b border-slate-800">
              <Search size={16} className="text-slate-400" />
              <input
                className="bg-transparent text-sm w-full focus:outline-none text-slate-100"
                placeholder="Search router tag, name, IP, or building…"
                autoFocus
                value={cmdQuery}
                onChange={e => setCmdQuery(e.target.value)}
              />
              <button onClick={() => setShowCmd(false)}><X size={16} className="text-slate-400" /></button>
            </div>
            <div className="max-h-72 overflow-y-auto divide-y divide-slate-800/60">
              {matchedRouters.length === 0 ? (
                <div className="p-4 text-xs text-slate-500 text-center">No matching routers.</div>
              ) : matchedRouters.map(r => (
                <button key={r.id}
                  onClick={() => { setShowCmd(false); navigate(`/routers/${r.id}`) }}
                  className="w-full text-left px-4 py-2.5 hover:bg-slate-800/70 flex items-center justify-between text-xs">
                  <span>
                    <span className="font-mono text-sky-400 mr-2">{r.tag_id}</span>
                    <span className="font-medium text-slate-200">{r.router_name}</span>
                    {r.building && <span className="text-slate-500 ml-2">· {r.building}</span>}
                  </span>
                  <span className="font-mono text-slate-400">{r.management_ip || '—'}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}

      {showPwModal && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
          onClick={e => { if (e.target === e.currentTarget) setShowPwModal(false) }}>
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-sm p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-base flex items-center gap-2"><Key size={16} /> Change Password</h2>
              <button onClick={() => setShowPwModal(false)}><X size={18} className="text-slate-400" /></button>
            </div>
            {pwMsg && (
              <div className={`text-xs rounded-lg p-2.5 border ${pwMsg.ok ? 'text-green-300 bg-green-950/40 border-green-800' : 'text-red-400 bg-red-950/40 border-red-800'}`}>
                {pwMsg.text}
              </div>
            )}
            <form onSubmit={handlePasswordChange} className="space-y-3">
              <div>
                <label className="label">Current Password</label>
                <input className="input" type="password" required value={pwForm.current}
                  onChange={e => setPwForm(f => ({ ...f, current: e.target.value }))} />
              </div>
              <div>
                <label className="label">New Password (min 12 chars)</label>
                <input className="input" type="password" required minLength={12} value={pwForm.next}
                  onChange={e => setPwForm(f => ({ ...f, next: e.target.value }))} />
              </div>
              <div className="flex gap-2 justify-end pt-1">
                <button type="button" className="btn-secondary text-xs" onClick={() => setShowPwModal(false)}>Close</button>
                <button type="submit" className="btn-primary text-xs">Update Password</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
