import { useEffect, useState } from 'react'
import { useRouterStore } from '../store/routerStore'
import { mikrotikApi } from '../services/api'
import { Wifi, WifiOff, HelpCircle, TrendingUp, Cpu, Users } from 'lucide-react'
import { Link } from 'react-router-dom'

const PALETTE = ['bg-blue-600', 'bg-green-600', 'bg-orange-500', 'bg-purple-600', 'bg-cyan-600', 'bg-slate-600']

function StatCard({ icon: Icon, label, value, color }) {
  return (
    <div className="card flex items-center gap-4">
      <div className={`p-3 rounded-xl ${color}`}>
        <Icon size={22} className="text-white" />
      </div>
      <div>
        <div className="text-2xl font-bold">{value ?? '—'}</div>
        <div className="text-xs text-slate-400">{label}</div>
      </div>
    </div>
  )
}

export default function Dashboard() {
  const { stats, fetchStats, routers, fetchRouters, sites, activeSiteId } = useRouterStore()
  const [gwHealth, setGwHealth] = useState(null)

  useEffect(() => {
    fetchStats()
    fetchRouters()
  }, [activeSiteId])

  const activeSite = sites.find(s => s.id === activeSiteId)

  useEffect(() => {
    setGwHealth(null)
    if (activeSite?.has_mikrotik_creds) {
      mikrotikApi.health(activeSite.id).then(setGwHealth).catch(() => {})
    }
  }, [activeSiteId, sites])

  const offline = routers.filter(r => r.status === 'OFFLINE').slice(0, 5)
  const powerEntries = Object.entries(stats?.power_breakdown || {})

  return (
    <div className="p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h1 className="text-xl font-bold">
            Dashboard {activeSite ? `· ${activeSite.name}` : '· All Sites'}
          </h1>
          <p className="text-sm text-slate-400">
            {activeSite
              ? `${activeSite.location || 'Site overview'}${activeSite.uplink_mbps ? ` · ${activeSite.uplink_mbps} Mbps uplink` : ''}`
              : `Live overview across ${sites.length} site${sites.length === 1 ? '' : 's'}`}
          </p>
        </div>
        {sites.length === 0 && (
          <Link to="/sites" className="btn-primary text-xs">
            + Add Your First Site
          </Link>
        )}
      </div>

      {/* Stats grid */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard icon={Wifi}       label="Total Routers" value={stats?.total}   color="bg-sky-700" />
        <StatCard icon={Wifi}       label="Online"        value={stats?.online}  color="bg-green-700" />
        <StatCard icon={WifiOff}    label="Offline"       value={stats?.offline} color="bg-red-800" />
        <StatCard icon={HelpCircle} label="Unknown"       value={stats?.unknown} color="bg-slate-700" />
      </div>

      {/* Live MikroTik Gateway Health (when site has API configured) */}
      {gwHealth && (
        <div className="card border-sky-800/60">
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3">
            <h2 className="text-sm font-semibold text-sky-400 flex items-center gap-2">
              <Cpu size={15} /> MikroTik Gateway: {gwHealth.board_name} (v{gwHealth.version})
            </h2>
            <span className="text-xs text-slate-400">Uptime: {gwHealth.uptime}</span>
          </div>
          <div className="grid grid-cols-3 gap-3 text-xs">
            <div className="bg-slate-950/60 rounded-lg p-3">
              <div className="text-slate-500 flex items-center gap-1"><Users size={12}/>Active Hotspot Users</div>
              <div className="text-xl font-bold text-green-400 mt-1">{gwHealth.active_hotspot_users}</div>
            </div>
            <div className="bg-slate-950/60 rounded-lg p-3">
              <div className="text-slate-500">CPU Load</div>
              <div className="text-xl font-bold mt-1">{gwHealth.cpu_load}%</div>
            </div>
            <div className="bg-slate-950/60 rounded-lg p-3">
              <div className="text-slate-500">Free Memory</div>
              <div className="text-xl font-bold mt-1">{gwHealth.free_memory_mb} / {gwHealth.total_memory_mb} MB</div>
            </div>
          </div>
        </div>
      )}

      {/* Power sources */}
      <div className="card">
        <h2 className="text-sm font-semibold mb-4 text-slate-300">Power Source Distribution</h2>
        {powerEntries.length === 0 ? (
          <p className="text-xs text-slate-500">No routers recorded yet.</p>
        ) : (
          <>
            <div className="flex gap-4 flex-wrap">
              {powerEntries.map(([src, count], idx) => (
                <div key={src} className="flex items-center gap-2">
                  <div className={`w-3 h-3 rounded-full ${PALETTE[idx % PALETTE.length]}`} />
                  <span className="text-sm text-slate-300">{src}: <span className="font-bold text-white">{count}</span></span>
                </div>
              ))}
            </div>
            {stats?.total > 0 && (
              <div className="mt-3 h-3 rounded-full bg-slate-800 overflow-hidden flex">
                {powerEntries.map(([src, count], idx) => (
                  <div key={src} className={`${PALETTE[idx % PALETTE.length]} h-full`}
                    style={{ width: `${(count / stats.total * 100) || 0}%` }} />
                ))}
              </div>
            )}
          </>
        )}
      </div>

      {/* Recent offline */}
      {offline.length > 0 && (
        <div className="card">
          <h2 className="text-sm font-semibold mb-3 text-red-400 flex items-center gap-2">
            <WifiOff size={14} /> Currently Offline
          </h2>
          <ul className="space-y-2">
            {offline.map(r => (
              <li key={r.id} className="flex items-center justify-between text-sm">
                <Link to={`/routers/${r.id}`} className="hover:underline">
                  <span className="font-mono text-sky-400">{r.tag_id}</span>
                  <span className="text-slate-300 ml-2">{r.router_name}</span>
                  {!activeSiteId && r.site_code && (
                    <span className="ml-2 text-[10px] bg-slate-800 text-slate-400 px-1.5 py-0.5 rounded">{r.site_code}</span>
                  )}
                </Link>
                <span className="text-slate-500 text-xs">{r.building || '—'}</span>
              </li>
            ))}
          </ul>
          <Link to="/monitor" className="mt-3 inline-block text-xs text-sky-400 hover:text-sky-300">
            View all in Monitor →
          </Link>
        </div>
      )}

      {/* Coverage */}
      {stats && (
        <div className="card">
          <div className="flex items-center justify-between mb-2">
            <span className="text-sm text-slate-400 flex items-center gap-1.5"><TrendingUp size={14}/>Network Coverage</span>
            <span className="font-bold text-lg">{stats.coverage_pct}%</span>
          </div>
          <div className="h-3 rounded-full bg-slate-800 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all ${stats.coverage_pct > 80 ? 'bg-green-500' : stats.coverage_pct > 50 ? 'bg-yellow-500' : 'bg-red-500'}`}
              style={{ width: `${stats.coverage_pct}%` }}
            />
          </div>
        </div>
      )}
    </div>
  )
}
