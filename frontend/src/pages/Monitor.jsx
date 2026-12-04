import { useEffect, useState } from 'react'
import { useRouterStore } from '../store/routerStore'
import { routerApi } from '../services/api'
import { RefreshCw, Wifi, WifiOff, Clock, Activity, X } from 'lucide-react'
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'

function StatusBadge({ status }) {
  if (status === 'ONLINE')  return <span className="status-online">🟢 ONLINE</span>
  if (status === 'OFFLINE') return <span className="status-offline">🔴 OFFLINE</span>
  return <span className="status-unknown">⚪ UNKNOWN</span>
}

export default function Monitor() {
  const { routers, fetchRouters, activeSiteId } = useRouterStore()
  const [selectedRouter, setSelectedRouter] = useState(null)
  const [events, setEvents] = useState([])
  const [autoRefresh, setAutoRefresh] = useState(true)
  const [lastRefresh, setLastRefresh] = useState(null)

  const refresh = async () => {
    await fetchRouters()
    setLastRefresh(new Date())
  }

  useEffect(() => {
    refresh()
  }, [activeSiteId])

  useEffect(() => {
    if (!autoRefresh) return
    const interval = setInterval(refresh, 60_000)
    return () => clearInterval(interval)
  }, [autoRefresh, activeSiteId])

  const loadUptime = async (r) => {
    setSelectedRouter(r)
    try {
      const data = await routerApi.uptime(r.id, 60)
      setEvents([...data].reverse())
    } catch {
      setEvents([])
    }
  }

  const offline = routers.filter(r => r.status === 'OFFLINE')
  const online  = routers.filter(r => r.status === 'ONLINE')
  const unknown = routers.filter(r => r.status === 'UNKNOWN')

  const chartData = events.map(e => ({
    time: new Date(e.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    ms: e.response_ms ?? 0,
    status: e.status,
  }))

  return (
    <div className="p-4 md:p-6 space-y-6">
      <div className="flex flex-wrap gap-3 items-center justify-between">
        <div>
          <h1 className="text-xl font-bold">Live Monitor</h1>
          <p className="text-xs text-slate-500 mt-0.5">
            {lastRefresh ? `Last refreshed ${lastRefresh.toLocaleTimeString()}` : 'Loading…'} · Click any router for latency history
          </p>
        </div>
        <div className="flex gap-3 items-center">
          <label className="flex items-center gap-2 text-sm cursor-pointer">
            <input type="checkbox" checked={autoRefresh} onChange={e => setAutoRefresh(e.target.checked)} />
            Auto-refresh (60s)
          </label>
          <button className="btn-secondary flex items-center gap-2" onClick={refresh}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-4">
        <div className="card text-center">
          <div className="text-2xl font-bold text-green-400">{online.length}</div>
          <div className="text-xs text-slate-400 mt-1 flex items-center justify-center gap-1"><Wifi size={12}/>Online</div>
        </div>
        <div className="card text-center">
          <div className="text-2xl font-bold text-red-400">{offline.length}</div>
          <div className="text-xs text-slate-400 mt-1 flex items-center justify-center gap-1"><WifiOff size={12}/>Offline</div>
        </div>
        <div className="card text-center">
          <div className="text-2xl font-bold text-slate-400">{unknown.length}</div>
          <div className="text-xs text-slate-400 mt-1 flex items-center justify-center gap-1"><Clock size={12}/>Unknown</div>
        </div>
      </div>

      {selectedRouter && (
        <div className="card space-y-3 border-sky-700/50">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Activity size={16} className="text-sky-400" />
              <span className="font-semibold text-sm">{selectedRouter.router_name} ({selectedRouter.tag_id}) — Ping Latency (ms)</span>
            </div>
            <button onClick={() => setSelectedRouter(null)}><X size={16} className="text-slate-400" /></button>
          </div>
          {chartData.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">No ping history recorded yet for this router.</p>
          ) : (
            <div className="h-52 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                  <YAxis stroke="#64748b" fontSize={11} unit="ms" />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }} />
                  <Area type="monotone" dataKey="ms" stroke="#0ea5e9" fill="#0ea5e9" fillOpacity={0.2} />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      )}

      {offline.length > 0 && (
        <div className="card border-red-800/50">
          <h2 className="text-sm font-semibold text-red-400 mb-3 flex items-center gap-2">
            <WifiOff size={14}/> Offline Routers ({offline.length})
          </h2>
          <div className="space-y-2">
            {offline.map(r => (
              <div key={r.id} onClick={() => loadUptime(r)}
                className="flex items-center justify-between bg-red-950/30 rounded-lg px-3 py-2.5 border border-red-900/40 cursor-pointer hover:bg-red-950/50">
                <div>
                  {!activeSiteId && r.site_code && (
                    <span className="text-[10px] font-mono bg-slate-800 text-slate-300 px-1.5 py-0.5 rounded mr-2">{r.site_code}</span>
                  )}
                  <span className="font-mono text-sky-400 text-xs">{r.tag_id}</span>
                  <span className="text-sm font-medium ml-2">{r.router_name}</span>
                  <span className="text-xs text-slate-500 ml-2">{r.building || '—'} · {r.floor_or_pole || '—'}</span>
                </div>
                <div className="text-right">
                  <div className="text-xs text-slate-500">IP: {r.management_ip || '—'}</div>
                  {r.last_seen_online && (
                    <div className="text-xs text-red-400">Last seen {new Date(r.last_seen_online).toLocaleString()}</div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="card">
        <h2 className="text-sm font-semibold mb-3">All Routers</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-xs text-slate-400 uppercase border-b border-slate-800">
              <tr>
                {!activeSiteId && <th className="pb-2 text-left font-medium pr-4">Site</th>}
                {['Tag', 'Name', 'IP', 'Status', 'Last Seen', 'Uptime 30d'].map(h => (
                  <th key={h} className="pb-2 text-left font-medium pr-4">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/50">
              {routers.map(r => (
                <tr key={r.id} className="hover:bg-slate-800/30 cursor-pointer" onClick={() => loadUptime(r)}>
                  {!activeSiteId && <td className="py-2.5 pr-4 font-mono text-xs text-slate-400">{r.site_code || '—'}</td>}
                  <td className="py-2.5 pr-4 font-mono text-sky-400 text-xs">{r.tag_id}</td>
                  <td className="py-2.5 pr-4">{r.router_name}</td>
                  <td className="py-2.5 pr-4 font-mono text-xs text-slate-400">{r.management_ip || '—'}</td>
                  <td className="py-2.5 pr-4"><StatusBadge status={r.status} /></td>
                  <td className="py-2.5 pr-4 text-xs text-slate-500">
                    {r.last_seen_online ? new Date(r.last_seen_online).toLocaleString() : '—'}
                  </td>
                  <td className="py-2.5 pr-4 text-xs">
                    {r.uptime_pct_30d != null ? `${r.uptime_pct_30d.toFixed(1)}%` : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
