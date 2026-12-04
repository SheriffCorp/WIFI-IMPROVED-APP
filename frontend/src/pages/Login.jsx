import { useEffect, useState } from 'react'
import { useAuthStore } from '../store/authStore'
import { settingsApi } from '../services/api'
import { Wifi, Lock } from 'lucide-react'

export default function Login() {
  const { login, loading, error } = useAuthStore()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [brand, setBrand] = useState({ brand_name: 'Wi-Fi Network Manager' })

  useEffect(() => {
    settingsApi.getPublic().then(setBrand).catch(() => {})
  }, [])

  const submit = async (e) => {
    e.preventDefault()
    await login(username, password)
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
      <div className="card w-full max-w-sm space-y-6 p-6">
        <div className="flex items-center gap-3">
          <div className="bg-sky-600 p-2.5 rounded-xl"><Wifi size={22} /></div>
          <div>
            <h1 className="text-lg font-bold">{brand.brand_name}</h1>
            <p className="text-xs text-slate-400">Multi-Site Operations Portal</p>
          </div>
        </div>

        {error && (
          <div className="text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">
            {error}
          </div>
        )}

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="label">Username</label>
            <input
              className="input"
              required
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="admin"
            />
          </div>
          <div>
            <label className="label">Password</label>
            <input
              className="input"
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </div>
          <button type="submit" disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2">
            <Lock size={14} /> {loading ? 'Signing in…' : 'Sign In'}
          </button>
        </form>

        <div className="text-[11px] text-slate-500 text-center border-t border-slate-800 pt-3">
          Default admin: <code className="text-slate-300">admin</code> / <code className="text-slate-300">admin123</code>
          {brand.support_phone && <div className="mt-1">Support: {brand.support_phone}</div>}
        </div>
      </div>
    </div>
  )
}
