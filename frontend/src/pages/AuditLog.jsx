import { useEffect, useState } from 'react'
import { auditApi } from '../services/api'
import { useAuthStore } from '../store/authStore'
import { History, RefreshCw } from 'lucide-react'

export default function AuditLog() {
  const { user } = useAuthStore()
  const [logs, setLogs] = useState([])
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      setLogs(await auditApi.list(150))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  if (user?.role !== 'ADMIN' && user?.role !== 'SUPER_ADMIN') {
    return <div className="p-6 text-slate-400">Admin access required.</div>
  }

  return (
    <div className="p-4 md:p-6 space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <History size={20} className="text-sky-400" /> Activity &amp; Audit Log
          </h1>
          <p className="text-sm text-slate-400">Security and operational trail across your workspace</p>
        </div>
        <button onClick={load} className="btn-secondary text-xs flex items-center gap-1.5">
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {loading ? (
        <div className="text-slate-400 text-sm">Loading…</div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-xs">
            <thead className="bg-slate-900 text-slate-400 uppercase">
              <tr>
                <th className="px-3 py-3 text-left">Time</th>
                <th className="px-3 py-3 text-left">Actor</th>
                <th className="px-3 py-3 text-left">Action</th>
                <th className="px-3 py-3 text-left">Target</th>
                <th className="px-3 py-3 text-left">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {logs.length === 0 && (
                <tr><td colSpan={5} className="py-8 text-center text-slate-500">No activity recorded yet.</td></tr>
              )}
              {logs.map(l => (
                <tr key={l.id} className="hover:bg-slate-800/40">
                  <td className="px-3 py-2.5 text-slate-400 whitespace-nowrap">{new Date(l.created_at).toLocaleString()}</td>
                  <td className="px-3 py-2.5 font-mono text-sky-400">{l.actor_username}</td>
                  <td className="px-3 py-2.5">
                    <span className="bg-slate-800 text-slate-200 px-2 py-0.5 rounded font-mono">{l.action}</span>
                  </td>
                  <td className="px-3 py-2.5">{l.target || '—'}</td>
                  <td className="px-3 py-2.5 text-slate-400">{l.details || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
