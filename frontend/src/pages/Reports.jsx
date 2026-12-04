import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { routerApi } from '../services/api'
import { useRouterStore } from '../store/routerStore'
import { FileBarChart, Printer, DollarSign, Activity, AlertOctagon, Zap } from 'lucide-react'

export default function Reports() {
  const { activeSiteId, sites } = useRouterStore()
  const [report, setReport] = useState(null)

  useEffect(() => {
    routerApi.reportsSummary(activeSiteId).then(setReport).catch(() => {})
  }, [activeSiteId])

  const activeSite = sites.find(s => s.id === activeSiteId)

  if (!report) return <div className="p-6 text-slate-400">Loading report…</div>

  return (
    <div className="p-4 md:p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <FileBarChart size={20} className="text-sky-400" />
            Executive Asset &amp; SLA Report {activeSite ? `· ${activeSite.name}` : '· All Sites'}
          </h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Generated {new Date().toLocaleString()} · Suitable for investor, insurance, and SLA reviews
          </p>
        </div>
        <button onClick={() => window.print()} className="btn-primary flex items-center gap-2 text-xs print:hidden">
          <Printer size={14} /> Print / Save PDF
        </button>
      </div>

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="card">
          <div className="text-xs text-slate-400 flex items-center gap-1"><DollarSign size={13}/>Total Asset Value</div>
          <div className="text-2xl font-bold mt-1">{report.total_asset_value.toLocaleString()}</div>
          <div className="text-[11px] text-slate-500">{report.valued_count} of {report.total_routers} valued</div>
        </div>
        <div className="card">
          <div className="text-xs text-slate-400 flex items-center gap-1"><Activity size={13}/>Avg 30-Day Uptime</div>
          <div className="text-2xl font-bold mt-1">{report.avg_uptime_pct != null ? `${report.avg_uptime_pct}%` : '—'}</div>
          <div className="text-[11px] text-slate-500">Across monitored routers</div>
        </div>
        <div className="card">
          <div className="text-xs text-slate-400 flex items-center gap-1"><AlertOctagon size={13}/>Offline Polls (24h)</div>
          <div className="text-2xl font-bold mt-1 text-red-400">{report.offline_events_24h}</div>
          <div className="text-[11px] text-slate-500">Failed ICMP checks</div>
        </div>
        <div className="card">
          <div className="text-xs text-slate-400 flex items-center gap-1"><Zap size={13}/>Power Feeds</div>
          <div className="text-2xl font-bold mt-1">{Object.keys(report.power_reliability).length}</div>
          <div className="text-[11px] text-slate-500">Distinct power groups</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card space-y-3">
          <h2 className="text-sm font-semibold">Power Source Reliability</h2>
          <table className="w-full text-xs">
            <thead className="text-slate-400 border-b border-slate-800">
              <tr>
                <th className="py-2 text-left">Power Source</th>
                <th className="py-2 text-right">Total</th>
                <th className="py-2 text-right">Online</th>
                <th className="py-2 text-right">Offline</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {Object.entries(report.power_reliability).map(([src, s]) => (
                <tr key={src}>
                  <td className="py-2 font-medium">{src}</td>
                  <td className="py-2 text-right">{s.total}</td>
                  <td className="py-2 text-right text-green-400">{s.online}</td>
                  <td className="py-2 text-right text-red-400">{s.offline}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="card space-y-3">
          <h2 className="text-sm font-semibold">Lowest Uptime Routers (30d)</h2>
          {report.unstable_routers.length === 0 ? (
            <p className="text-xs text-slate-500">No uptime history recorded yet.</p>
          ) : (
            <table className="w-full text-xs">
              <thead className="text-slate-400 border-b border-slate-800">
                <tr>
                  <th className="py-2 text-left">Tag</th>
                  <th className="py-2 text-left">Router</th>
                  <th className="py-2 text-right">30d Uptime</th>
                  <th className="py-2 text-right">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {report.unstable_routers.map(r => (
                  <tr key={r.id}>
                    <td className="py-2 font-mono text-sky-400">
                      <Link to={`/routers/${r.id}`} className="hover:underline">{r.tag_id}</Link>
                    </td>
                    <td className="py-2">{r.router_name}</td>
                    <td className="py-2 text-right font-semibold">{r.uptime_pct_30d}%</td>
                    <td className="py-2 text-right">{r.status}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>
    </div>
  )
}
