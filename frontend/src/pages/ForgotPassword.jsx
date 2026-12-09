import { useState } from 'react'
import { Link } from 'react-router-dom'
import { authApi } from '../services/api'
import { Mail, Wifi } from 'lucide-react'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(null)
  const [loading, setLoading] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const res = await authApi.forgotPassword(email)
      setSent(res.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
      <div className="card w-full max-w-sm p-6 space-y-5">
        <div className="flex items-center gap-3">
          <div className="bg-sky-600 p-2 rounded-xl"><Wifi size={20} /></div>
          <div>
            <h1 className="text-lg font-bold">Forgot Password</h1>
            <p className="text-xs text-slate-400">We&apos;ll email you a reset link</p>
          </div>
        </div>
        {sent ? (
          <div className="text-xs text-green-300 bg-green-950/40 border border-green-800 rounded-lg p-3">{sent}</div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <div>
              <label className="label">Email Address</label>
              <input className="input" type="email" required value={email} onChange={e => setEmail(e.target.value)} />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2">
              <Mail size={14} /> {loading ? 'Sending…' : 'Send Reset Link'}
            </button>
          </form>
        )}
        <div className="text-xs text-center text-slate-400">
          <Link to="/login" className="text-sky-400 hover:underline">Back to Sign In</Link>
        </div>
      </div>
    </div>
  )
}

