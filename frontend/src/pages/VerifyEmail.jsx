import { useEffect, useState } from 'react'
import { useSearchParams, Link } from 'react-router-dom'
import { authApi } from '../services/api'
import { CheckCircle, XCircle, Wifi } from 'lucide-react'

export default function VerifyEmail() {
  const [params] = useSearchParams()
  const token = params.get('token')
  const [state, setState] = useState({ loading: true, ok: false, message: '' })

  useEffect(() => {
    if (!token) {
      setState({ loading: false, ok: false, message: 'Missing verification token.' })
      return
    }
    authApi.verifyEmail(token)
      .then(res => setState({ loading: false, ok: true, message: res.message }))
      .catch(err => setState({ loading: false, ok: false, message: err.response?.data?.detail || 'Verification failed.' }))
  }, [token])

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-950 p-4">
      <div className="card w-full max-w-sm p-6 space-y-5 text-center">
        <div className="mx-auto bg-sky-600 p-3 rounded-xl w-fit"><Wifi size={22} /></div>
        <h1 className="text-lg font-bold">Email Verification</h1>
        {state.loading ? (
          <p className="text-sm text-slate-400">Verifying your email…</p>
        ) : state.ok ? (
          <div className="space-y-4">
            <div className="text-sm text-green-300 flex flex-col items-center gap-2">
              <CheckCircle size={32} className="text-green-400" />
              {state.message}
            </div>
            <Link to="/login" className="btn-primary block">Sign In Now</Link>
          </div>
        ) : (
          <div className="space-y-4">
            <div className="text-sm text-red-400 flex flex-col items-center gap-2">
              <XCircle size={32} />
              {state.message}
            </div>
            <Link to="/login" className="btn-secondary block">Back to Login</Link>
          </div>
        )}
      </div>
    </div>
  )
}
