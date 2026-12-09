import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuthStore } from '../store/authStore'
import { authApi, settingsApi } from '../services/api'
import { Wifi, Lock, KeyRound } from 'lucide-react'

export default function Login() {
  const { login, loading, error } = useAuthStore()
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [brand, setBrand] = useState({ brand_name: 'Wi-Fi Network Manager' })
  const [showOtpBox, setShowOtpBox] = useState(false)
  const [otpEmail, setOtpEmail] = useState('')
  const [otp, setOtp] = useState('')
  const [otpMsg, setOtpMsg] = useState(null)
  const [otpErr, setOtpErr] = useState(null)

  useEffect(() => {
    settingsApi.getPublic().then(setBrand).catch(() => {})
  }, [])

  useEffect(() => {
    if (error && error.toLowerCase().includes('verified')) {
      setShowOtpBox(true)
      if (username.includes('@')) setOtpEmail(username)
    }
  }, [error])

  const submit = async (e) => {
    e.preventDefault()
    setOtpMsg(null)
    await login(username, password)
  }

  const handleVerifyOtp = async (e) => {
    e.preventDefault()
    setOtpErr(null)
    setOtpMsg(null)
    try {
      const res = await authApi.verifyOtp(otpEmail, otp)
      setOtpMsg(res.message)
      setShowOtpBox(false)
      setOtp('')
      if (username && password) {
        await login(username, password)
      }
    } catch (err) {
      setOtpErr(err.response?.data?.detail || 'Invalid 6-digit code')
    }
  }

  const handleResend = async () => {
    const email = otpEmail || prompt('Enter the email address you registered with:')
    if (!email) return
    setOtpEmail(email)
    setOtpErr(null)
    const res = await authApi.resendVerification(email)
    setOtpMsg(res.message)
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

        {error && !showOtpBox && (
          <div className="text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">{error}</div>
        )}
        {otpMsg && (
          <div className="text-xs text-green-300 bg-green-950/40 border border-green-800 rounded-lg p-2.5">{otpMsg}</div>
        )}

        {showOtpBox ? (
          <form onSubmit={handleVerifyOtp} className="space-y-3.5 bg-slate-950/60 border border-sky-800/60 rounded-xl p-4">
            <div className="text-xs font-semibold text-sky-300">Verify Email with 6-Digit OTP</div>
            {otpErr && <div className="text-xs text-red-400">{otpErr}</div>}
            <div>
              <label className="label">Registered Email</label>
              <input className="input" type="email" required value={otpEmail}
                onChange={e => setOtpEmail(e.target.value)} placeholder="you@yourisp.com" />
            </div>
            <div>
              <label className="label">6-Digit Code</label>
              <input className="input text-center text-xl font-mono tracking-[0.35em]" required maxLength={6}
                placeholder="000000" value={otp} onChange={e => setOtp(e.target.value.replace(/\D/g, ''))} />
            </div>
            <button type="submit" disabled={otp.length < 6} className="btn-primary w-full flex items-center justify-center gap-2 text-xs">
              <KeyRound size={14} /> Verify &amp; Sign In
            </button>
            <div className="flex justify-between text-xs text-slate-400">
              <button type="button" onClick={handleResend} className="text-sky-400 hover:underline">Resend code</button>
              <button type="button" onClick={() => setShowOtpBox(false)} className="hover:underline">Back to Login</button>
            </div>
          </form>
        ) : (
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
        )}

        <div className="text-xs text-slate-400 text-center border-t border-slate-800 pt-3 space-y-1.5">
          <div>
            New Wi-Fi reseller? <Link to="/register" className="text-sky-400 font-semibold hover:underline">Create an account</Link>
          </div>
          {!showOtpBox && (
            <div>
              <button type="button" onClick={() => setShowOtpBox(true)} className="text-sky-400 hover:underline">
                Have a 6-digit OTP? Verify email
              </button>
            </div>
          )}
          {brand.support_phone && <div className="text-[11px] text-slate-500">Support: {brand.support_phone}</div>}
        </div>
      </div>
    </div>
  )
}
