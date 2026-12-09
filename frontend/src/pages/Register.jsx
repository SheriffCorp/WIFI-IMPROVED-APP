import { useState } from 'react'
import { Link } from 'react-router-dom'
import { authApi } from '../services/api'
import { Wifi, UserPlus, CheckCircle } from 'lucide-react'

export default function Register() {
  const [form, setForm] = useState({
    company_name: '', username: '', email: '', phone: '', password: ''
  })
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [done, setDone] = useState(null)

  const submit = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    try {
      const res = await authApi.register(form)
      setDone(res)
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
      <div className="card w-full max-w-md space-y-5 p-6">
        <div className="flex items-center gap-3">
          <div className="bg-sky-600 p-2.5 rounded-xl"><Wifi size={22} /></div>
          <div>
            <h1 className="text-lg font-bold">Create Your Wi-Fi Ops Account</h1>
            <p className="text-xs text-slate-400">Start with a 14-day free trial</p>
          </div>
        </div>

        {done ? (
          <div className="space-y-4">
            <div className="bg-green-950/40 border border-green-800 rounded-xl p-4 text-sm text-green-300 flex gap-3">
              <CheckCircle size={20} className="shrink-0 mt-0.5" />
              <div>
                <div className="font-semibold">Account Created!</div>
                <p className="text-xs mt-1 text-green-200/80">{done.message}</p>
              </div>
            </div>
            <Link to="/login" className="btn-primary w-full block text-center">Go to Sign In</Link>
          </div>
        ) : (
          <form onSubmit={submit} className="space-y-3.5">
            {error && (
              <div className="text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">{error}</div>
            )}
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
              <label className="label">Password (min 6 chars) *</label>
              <input className="input" type="password" required minLength={6} placeholder="••••••••"
                value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full flex items-center justify-center gap-2">
              <UserPlus size={15} /> {loading ? 'Creating Account…' : 'Create Account'}
            </button>
          </form>
        )}

        <div className="text-xs text-slate-400 text-center border-t border-slate-800 pt-3">
          Already have an account? <Link to="/login" className="text-sky-400 hover:underline">Sign In</Link>
        </div>
      </div>
    </div>
  )
}

