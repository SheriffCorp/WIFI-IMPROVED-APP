import { useState } from 'react'
import { useSearchParams, Link } from 'react-router-dom'
import { authApi } from '../services/api'
import { CheckCircle, KeyRound, Wifi } from 'lucide-react'

export default function VerifyEmail() {
  const [params] = useSearchParams()
  const [email, setEmail] = useState(params.get('email') || '')
  const [otp, setOtp] = useState('')
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)
  const [done, setDone] = useState(false)
  const [loading, setLoading] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setErr(null)
    setMsg(null)
    try {
      const res = await authApi.verifyOtp(email, otp)
      setMsg(res.message)
      setDone(true)
    } catch (e2) {
      setErr(e2.response?.data?.detail || 'Verification failed.')
    } finally {
      setLoading(false)
    }
  }

  const resend = async () => {
    if (!email) return setErr('Enter your email first.')
    setErr(null)
    const res = await authApi.resendVerification(email)
    setMsg(res.message)
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
      <div className="card w-full max-w-sm p-6 space-y-5">
        <div className="flex items-center gap-3">
          <div className="bg-sky-600 p-2.5 rounded-xl"><Wifi size={20} /></div>
          <div>
            <h1 className="text-lg font-bold">Verify Your Email</h1>
            <p className="text-xs text-slate-400">Enter the 6-digit OTP sent to your email</p>
          </div>
        </div>

        {err && <div className="text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">{err}</div>}
        {msg && <div className="text-xs text-green-300 bg-green-950/40 border border-green-800 rounded-lg p-2.5">{msg}</div>}

        {done ? (
          <div className="text-center space-y-4">
            <CheckCircle size={36} className="mx-auto text-green-400" />
            <Link to="/login" className="btn-primary block">Sign In Now</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <div>
              <label className="label">Email Address</label>
              <input className="input" type="email" required value={email} onChange={e => setEmail(e.target.value)} />
            </div>
            <div>
              <label className="label">6-Digit OTP Code</label>
              <input
                className="input text-center text-2xl font-mono tracking-[0.4em]"
                required
                maxLength={6}
                placeholder="000000"
                value={otp}
                onChange={e => setOtp(e.target.value.replace(/\D/g, ''))}
              />
            </div>
            <button type="submit" disabled={loading || otp.length < 6}
              className="btn-primary w-full flex items-center justify-center gap-2">
              <KeyRound size={14} /> {loading ? 'Verifying…' : 'Verify Code'}
            </button>
            <div className="flex justify-between text-xs text-slate-400">
              <button type="button" onClick={resend} className="text-sky-400 hover:underline">Resend OTP</button>
              <Link to="/login" className="hover:underline">Back to Sign In</Link>
            </div>
          </form>
        )}
      </div>
    </div>
  )
}
