import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { routerApi } from '../services/api'
import AuthImage from '../components/AuthImage'
import { useAuthStore } from '../store/authStore'
import { ArrowLeft, Activity, Wrench, AlertTriangle, Upload, Zap } from 'lucide-react'
import { ResponsiveContainer, AreaChart, Area, XAxis, YAxis, Tooltip, CartesianGrid } from 'recharts'

export default function RouterDetail() {
  const { id } = useParams()
  const { user } = useAuthStore()
  const canEdit = user?.role === 'ADMIN' || user?.role === 'SUPER_ADMIN' || user?.role === 'TECHNICIAN'

  const [router, setRouter] = useState(null)
  const [blast, setBlast] = useState([])
  const [events, setEvents] = useState([])
  const [logs, setLogs] = useState([])
  const [pingResult, setPingResult] = useState(null)
  const [pinging, setPinging] = useState(false)
  const [logForm, setLogForm] = useState({ action_type: 'REPAIR', description: '' })

  const loadAll = async () => {
    const [r, b, u, m] = await Promise.all([
      routerApi.get(id),
      routerApi.blastRadius(id),
      routerApi.uptime(id, 40),
      routerApi.listMaintenance(id),
    ])
    setRouter(r)
    setBlast(b)
    setEvents([...u].reverse())
    setLogs(m)
  }

  useEffect(() => { loadAll() }, [id])

  const handlePingNow = async () => {
    setPinging(true)
    setPingResult(null)
    try {
      const res = await routerApi.pingNow(id)
      setPingResult(res)
      loadAll()
    } catch (err) {
      setPingResult({ error: err.response?.data?.detail || err.message })
    } finally {
      setPinging(false)
    }
  }

  const handlePhoto = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    await routerApi.uploadPhoto(id, file)
    loadAll()
  }

  const submitLog = async (e) => {
    e.preventDefault()
    if (!logForm.description.trim()) return
    await routerApi.addMaintenance(id, logForm)
    setLogForm({ action_type: 'REPAIR', description: '' })
    loadAll()
  }

  if (!router) return <div className="p-6 text-slate-400">Loading router…</div>

  const chartData = events.map(e => ({
    time: new Date(e.recorded_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    ms: e.response_ms ?? 0,
  }))

  return (
    <div className="p-4 md:p-6 space-y-6 max-w-5xl">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Link to="/inventory" className="btn-secondary py-1.5 px-3 text-xs flex items-center gap-1">
            <ArrowLeft size={14} /> Inventory
          </Link>
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-sky-400 text-sm">{router.tag_id}</span>
              <span className={router.status === 'ONLINE' ? 'status-online' : router.status === 'OFFLINE' ? 'status-offline' : 'status-unknown'}>
                {router.status}
              </span>
            </div>
            <h1 className="text-xl font-bold">{router.router_name}</h1>
          </div>
        </div>

        <div className="flex gap-2">
          {router.management_ip && (
            <button onClick={handlePingNow} disabled={pinging} className="btn-primary flex items-center gap-1.5 text-xs">
              <Zap size={14} /> {pinging ? 'Pinging…' : 'Ping Now'}
            </button>
          )}
          {canEdit && (
            <label className="btn-secondary flex items-center gap-1.5 text-xs cursor-pointer">
              <Upload size={14} /> Photo
              <input type="file" accept="image/*" capture="environment" className="hidden" onChange={handlePhoto} />
            </label>
          )}
        </div>
      </div>

      {pingResult && (
        <div className={`card text-xs ${pingResult.error ? 'border-red-700 text-red-300' : pingResult.reachable ? 'border-green-700 text-green-300' : 'border-red-700 text-red-300'}`}>
          {pingResult.error
            ? pingResult.error
            : pingResult.reachable
              ? `🟢 Reachable in ${pingResult.response_ms} ms`
              : `🔴 Unreachable (timeout)`}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="card md:col-span-2 grid grid-cols-2 gap-3 text-xs">
          {[
            ['Site', `${router.site_code || ''} · ${router.site_name || '—'}`],
            ['Management IP', router.management_ip || '—'],
            ['BSSID 2.4GHz', router.bssid_2ghz || '—'],
            ['SSID', router.ssid || '—'],
            ['Building', router.building || '—'],
            ['Floor / Pole', router.floor_or_pole || '—'],
            ['Power Source', `${router.power_source}${router.power_chain_order ? ` (#${router.power_chain_order})` : ''}`],
            ['Upstream Parent', router.upstream_router_name || 'Root / None'],
            ['Hardware Model', router.hardware_model || '—'],
            ['30d Uptime', router.uptime_pct_30d != null ? `${router.uptime_pct_30d}%` : '—'],
            ['Asset Value', router.purchase_cost != null ? `${router.purchase_cost}` : '—'],
            ['Installed Date', router.installed_at || '—'],
          ].map(([k, v]) => (
            <div key={k} className="bg-slate-950/60 rounded-lg p-2.5">
              <div className="text-slate-500">{k}</div>
              <div className="font-medium text-slate-200 mt-0.5 break-all">{v}</div>
            </div>
          ))}
        </div>

        <div className="card flex flex-col items-center justify-center">
          {router.photo_url ? (
            <AuthImage src={router.photo_url} alt={router.router_name} className="w-full h-52 object-cover rounded-lg" />
          ) : (
            <div className="text-xs text-slate-500 py-16 text-center">No installation photo yet.</div>
          )}
        </div>
      </div>

      {/* Latency Chart */}
      <div className="card space-y-3">
        <h2 className="text-sm font-semibold flex items-center gap-2">
          <Activity size={15} className="text-sky-400" /> Ping Latency History (ms)
        </h2>
        {chartData.length === 0 ? (
          <p className="text-xs text-slate-500 py-6 text-center">No ping history yet.</p>
        ) : (
          <div className="h-48 w-full">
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

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {/* Blast Radius */}
        <div className="card space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <AlertTriangle size={15} className="text-amber-400" /> Downstream Blast Radius ({blast.length})
          </h2>
          {blast.length === 0 ? (
            <p className="text-xs text-slate-500">Leaf node — no downstream routers depend on this unit.</p>
          ) : (
            <ul className="space-y-1.5 text-xs">
              {blast.map(b => (
                <li key={b.id} className="flex items-center justify-between bg-slate-950/60 px-3 py-2 rounded-lg">
                  <Link to={`/routers/${b.id}`} className="text-sky-400 hover:underline">
                    {b.tag_id} · {b.router_name}
                  </Link>
                  <span className="text-slate-400">{b.status}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Maintenance Log */}
        <div className="card space-y-3">
          <h2 className="text-sm font-semibold flex items-center gap-2">
            <Wrench size={15} className="text-sky-400" /> Maintenance &amp; Repair Log
          </h2>
          {canEdit && (
            <form onSubmit={submitLog} className="flex gap-2">
              <select className="input w-32 text-xs" value={logForm.action_type}
                onChange={e => setLogForm(f => ({ ...f, action_type: e.target.value }))}>
                <option value="REPAIR">REPAIR</option>
                <option value="REBOOT">REBOOT</option>
                <option value="INSPECTION">INSPECT</option>
                <option value="NOTE">NOTE</option>
              </select>
              <input className="input text-xs flex-1" placeholder="Log work done…" required
                value={logForm.description} onChange={e => setLogForm(f => ({ ...f, description: e.target.value }))} />
              <button type="submit" className="btn-primary text-xs px-3">Add</button>
            </form>
          )}
          <div className="space-y-2 max-h-56 overflow-y-auto">
            {logs.length === 0 && <p className="text-xs text-slate-500">No maintenance entries yet.</p>}
            {logs.map(l => (
              <div key={l.id} className="bg-slate-950/60 rounded-lg p-2.5 text-xs">
                <div className="flex items-center justify-between text-slate-400 mb-1">
                  <span className="font-bold text-sky-400">{l.action_type}</span>
                  <span>{l.author_username} · {new Date(l.created_at).toLocaleString()}</span>
                </div>
                <div className="text-slate-200">{l.description}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
