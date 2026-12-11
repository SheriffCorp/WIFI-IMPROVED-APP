import { useState } from 'react'
import { Link } from 'react-router-dom'
import { authApi } from '../services/api'
import { Wifi, UserPlus, CheckCircle, KeyRound } from 'lucide-react'

export default function Register() {
  const [form, setForm] = useState({
    company_name: '', username: '', email: '', phone: '', password: ''
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [step, setStep] = useState('form') // 'form' | 'otp' | 'verified'
  const [otp, setOtp] = useState('')
  const [infoMsg, setInfoMsg] = useState('')

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const res = await authApi.register(form)
      setInfoMsg(res.message)
      setStep('otp')
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  const verifyOtp = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const res = await authApi.verifyOtp(form.email, otp)
      setInfoMsg(res.message)
      setStep('verified')
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  const resendOtp = async () => {
    setError(null)
    try {
      const res = await authApi.resendVerification(form.email)
      setInfoMsg(res.message)
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
      <div className="card w-full max-w-md space-y-5 p-6">
        <div className="flex items-center gap-3">
          <div className="bg-sky-600 p-2.5 rounded-xl"><Wifi size={22} /></div>
          <div>
            <h1 className="text-lg font-bold">
              {step === 'otp' ? 'Enter Verification Code' : 'Create Your Wi-Fi Ops Account'}
            </h1>
            <p className="text-xs text-slate-400">
              {step === 'otp' ? `Sent to ${form.email}` : 'Start with a 14-day free trial'}
            </p>
          </div>
        </div>

        {error && (
          <div className="text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">{error}</div>
        )}

        {step === 'verified' ? (
          <div className="space-y-4">
            <div className="bg-green-950/40 border border-green-800 rounded-xl p-4 text-sm text-green-300 flex gap-3">
              <CheckCircle size={20} className="shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold">Email Verified!</div>
                <p className="text-xs mt-1 text-green-200/80">{infoMsg}</p>
              </div>
            </div>
            <Link to="/login" className="btn-primary w-full block text-center">Sign In Now</Link>
          </div>
        ) : step === 'otp' ? (
          <form onSubmit={verifyOtp} className="space-y-4">
            {infoMsg && (
              <div className="text-xs text-sky-300 bg-sky-950/40 border border-sky-800 rounded-lg p-2.5">{infoMsg}</div>
            )}
            <div>
              <label className="label">6-Digit OTP Code</label>
              <input
                className="input text-center text-2xl font-mono tracking-[0.4em]"
                required
                maxLength={6}
                placeholder="000000"
                autoFocus
                value={otp}
                onChange={e => setOtp(e.target.value.replace(/\D/g, ''))}
              />
            </div>
            <button type="submit" disabled={loading || otp.length < 6}
              className="btn-primary w-full flex items-center justify-center gap-2">
              <KeyRound size={15} /> {loading ? 'Verifying…' : 'Verify Code'}
            </button>
            <div className="flex items-center justify-between text-xs text-slate-400">
              <button type="button" onClick={resendOtp} className="text-sky-400 hover:underline">
                Resend 6-digit code
              </button>
              <Link to="/login" className="hover:underline">Back to Sign In</Link>
            </div>
          </form>
        ) : (
          <form onSubmit={submit} className="space-y-3.5">
            <div>
              <label className="label">Company / ISP Name *</label>
              <input className="input" required placeholder="e.g. FastNet Wi-Fi"
                value={form.company_name} onChange={e => setForm(f => ({ ...f, company_name: e.target.value }))} />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="label">Username *</label>
                <input className="input" required placeholder="fastnet"
                  value={form.username} onChange={e => setForm(f => ({ ...f, username: e.target.value }))} />
              </div>
              <div>
                <label className="label">Phone</label>
                <input className="input" placeholder="+2547..."
                  value={form.phone} onChange={e => setForm(f => ({ ...f, phone: e.target.value }))} />
              </div>
            </div>
            <div>
              <label className="label">Email Address *</label>
              <input className="input" type="email" required placeholder="you@yourisp.com"
                value={form.email} onChange={e => setForm(f => ({ ...f, email: e.target.value }))} />
            </div>
            <div>
              <label className="label">Password (min 12 chars) *</label>
              <input className="input" type="password" required minLength={12} placeholder="••••••••••••"
                value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2">
              <UserPlus size={15} /> {loading ? 'Creating Account…' : 'Create Account'}
            </button>
          </form>
        )}

        {step === 'form' && (
          <div className="text-xs text-slate-400 text-center border-t border-slate-800 pt-3">
            Already have an account? <Link to="/login" className="text-sky-400 hover:underline">Sign In</Link>
          </div>
        )}
      </div>
    </div>
  )
}
