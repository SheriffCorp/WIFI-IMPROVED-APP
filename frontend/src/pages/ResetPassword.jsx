import { useState } from 'react'
import { useSearchParams, Link } from 'react-router-dom'
import { authApi } from '../services/api'
import { Lock, Wifi } from 'lucide-react'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [password, setPassword] = useState('')
  const [msg, setMsg] = useState(null)
  const [err, setErr] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    setErr(null)
    try {
      const res = await authApi.resetPassword(token, password)
      setMsg(res.message)
    } catch (e2) {
      setErr(e2.response?.data?.detail || 'Reset failed')
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
      <div className="card w-full max-w-sm p-6 space-y-5">
        <div className="flex items-center gap-3">
          <div className="bg-sky-600 p-2 rounded-xl"><Wifi size={20} /></div>
          <h1 className="text-lg font-bold">Set New Password</h1>
        </div>
        {msg ? (
          <div className="space-y-4">
            <div className="text-xs text-green-300 bg-green-950/40 border border-green-800 rounded-lg p-3">{msg}</div>
            <Link to="/login" className="btn-primary block text-center">Sign In</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            {err && <div className="text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">{err}</div>}
            <div>
              <label className="label">New Password (min 12 chars)</label>
              <input className="input" type="password" required minLength={12} value={password} onChange={e => setPassword(e.target.value)} />
            </div>
            <button type="submit" className="btn-primary w-full flex items-center justify-center gap-2">
              <Lock size={14} /> Reset Password
            </button>
          </form>
        )}
      </div>
    </div>
  )
}

