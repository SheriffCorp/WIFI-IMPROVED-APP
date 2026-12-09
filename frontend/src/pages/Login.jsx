import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { authApi, settingsApi } from '../services/api'
import { Wifi, Lock } from 'lucide-react'

export default function Login() {
  const { login, loading, error } = useAuthStore()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [brand, setBrand] = useState({ brand_name: 'Wi-Fi Network Manager' })
  const [resendMsg, setResendMsg] = useState(null)

  useEffect(() => {
    settingsApi.getPublic().then(setBrand).catch(() => {})
  }, [])

  const submit = async (e) => {
    e.preventDefault()
    setResendMsg(null)
    await login(username, password)
  }

  const handleResend = async () => {
    const email = prompt('Enter the email address you registered with:')
    if (!email) return
    const res = await authApi.resendVerification(email)
    setResendMsg(res.message)
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
      <div className="card w-full max-w-sm space-y-5 p-6">
        <div className="flex items-center gap-3">
          <div className="bg-sky-600 p-2.5 rounded-xl"><Wifi size={22} /></div>
          <div>
            <h1 className="text-lg font-bold">{brand.brand_name}</h1>
            <p className="text-xs text-slate-400">Multi-Site Operations Portal</p>
          </div>
        </div>

        {error && (
          <div className="text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5 space-y-1.5">
            <div>{error}</div>
            {error.toLowerCase().includes('verified') && (
              <div className="flex gap-3">
                <Link to="/verify-email" className="text-sky-400 underline">Enter 6-digit OTP</Link>
                <button type="button" onClick={handleResend} className="text-sky-400 underline">
                  Resend code
                </button>
              </div>
            )}
          </div>
        )}
        {resendMsg && (
          <div className="text-xs text-green-300 bg-green-950/40 border border-green-800 rounded-lg p-2.5">{resendMsg}</div>
        )}

        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="label">Username or Email</label>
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
            <div className="flex items-center justify-between">
              <label className="label">Password</label>
              <Link to="/forgot-password" className="text-[11px] text-sky-400 hover:underline mb-1">Forgot?</Link>
            </div>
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

        <div className="text-xs text-slate-400 text-center border-t border-slate-800 pt-3 space-y-1.5">
          <div>
            New Wi-Fi reseller? <Link to="/register" className="text-sky-400 font-semibold hover:underline">Create an account</Link>
          </div>
          {brand.support_phone && <div className="text-[11px] text-slate-500">Support: {brand.support_phone}</div>}
        </div>
      </div>
    </div>
  )
}
