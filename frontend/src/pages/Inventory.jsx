import { useEffect, useMemo, useState } from 'react'
import { useSearchParams, Link } from 'react-router-dom'
import { useRouterStore } from '../store/routerStore'
import { useAuthStore } from '../store/authStore'
import { routerApi } from '../services/api'
import LabelSheetModal from '../components/LabelSheetModal'
import {
  Search, Plus, Trash2, Edit2, X, Upload, MapPin,
  Download, QrCode, WifiOff, RefreshCw, FileUp
} from 'lucide-react'

const STATUS_OPTS = ['ONLINE', 'OFFLINE', 'UNKNOWN']
const POWER_SUGGESTIONS = ['Grid-A', 'Grid-B', 'Grid-C', 'Solar', 'Generator', 'UPS', 'Unknown']
const OFFLINE_QUEUE_KEY = 'wifi_offline_queue'

function StatusBadge({ status }) {
  const cls = status === 'ONLINE' ? 'status-online' : status === 'OFFLINE' ? 'status-offline' : 'status-unknown'
  const dot = status === 'ONLINE' ? '🟢' : status === 'OFFLINE' ? '🔴' : '⚪'
  return <span className={cls}>{dot} {status}</span>
}

const EMPTY = {
  site_id: '', tag_id: '', router_name: '', bssid_2ghz: '', management_ip: '',
  building: '', floor_or_pole: '', gps_lat: '', gps_lon: '',
  power_source: 'Unknown', power_chain_order: '', upstream_router_id: '',
  hardware_model: '', ssid: '', purchase_cost: '', installed_at: '', notes: ''
}

export default function Inventory() {
  const {
    sites, activeSiteId, routers, loading, filters,
    setFilter, fetchRouters, fetchSites, addRouter, updateRouter, deleteRouter
  } = useRouterStore()
  const { user } = useAuthStore()
  const [searchParams] = useSearchParams()

  const canEdit = user?.role === 'ADMIN' || user?.role === 'SUPER_ADMIN' || user?.role === 'TECHNICIAN'
  const isAdmin = user?.role === 'ADMIN' || user?.role === 'SUPER_ADMIN'

  const [showForm, setShowForm] = useState(false)
  const [showLabels, setShowLabels] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState(null)
  const [notice, setNotice] = useState(null)
  const [gpsLoading, setGpsLoading] = useState(false)
  const [offlineQueue, setOfflineQueue] = useState(() => {
    try { return JSON.parse(localStorage.getItem(OFFLINE_QUEUE_KEY) || '[]') } catch { return [] }
  })

  useEffect(() => {
    const q = searchParams.get('search')
    if (q) setFilter('search', q)
    fetchSites()
  }, [])

  useEffect(() => { fetchRouters() }, [activeSiteId])

  const filteredRouters = useMemo(() => {
    const q = filters.search.trim().toLowerCase()
    const b = filters.building.trim().toLowerCase()
    return routers.filter((r) => {
      if (q) {
        const hay = `${r.tag_id || ''} ${r.router_name || ''} ${r.management_ip || ''} ${r.bssid_2ghz || ''} ${r.building || ''}`.toLowerCase()
        if (!hay.includes(q)) return false
      }
      if (b && !(r.building || '').toLowerCase().includes(b)) return false
      if (filters.power_source && r.power_source !== filters.power_source) return false
      if (filters.status && r.status !== filters.status) return false
      return true
    })
  }, [routers, filters])

  const saveQueue = (q) => {
    setOfflineQueue(q)
    localStorage.setItem(OFFLINE_QUEUE_KEY, JSON.stringify(q))
  }

  const syncOfflineQueue = async () => {
    if (offlineQueue.length === 0) return
    const remaining = []
    let synced = 0
    for (const item of offlineQueue) {
      try {
        await addRouter(item)
        synced++
      } catch {
        remaining.push(item)
      }
    }
    saveQueue(remaining)
    if (synced > 0) {
      setNotice(`Synced ${synced} offline router(s) to server.`)
      fetchRouters()
    }
  }

  useEffect(() => {
    window.addEventListener('online', syncOfflineQueue)
    return () => window.removeEventListener('online', syncOfflineQueue)
  }, [offlineQueue])

  const suggestNextTag = (siteId) => {
    const site = sites.find(s => s.id === Number(siteId))
    if (!site) return ''
    const count = routers.filter(r => r.site_id === Number(siteId)).length
    return `${site.code}-${String(count + 1).padStart(3, '0')}`
  }

  const openCreate = () => {
    setEditing(null)
    setError(null)
    const defaultSite = activeSiteId || (sites[0]?.id ?? '')
    setForm({ ...EMPTY, site_id: defaultSite, tag_id: suggestNextTag(defaultSite) })
    setShowForm(true)
  }

  const openEdit = (r) => {
    setEditing(r)
    setError(null)
    setForm({
      ...EMPTY,
      ...r,
      site_id: r.site_id ?? '',
      gps_lat: r.gps_lat ?? '',
      gps_lon: r.gps_lon ?? '',
      power_chain_order: r.power_chain_order ?? '',
      upstream_router_id: r.upstream_router_id ?? '',
      purchase_cost: r.purchase_cost ?? '',
      installed_at: r.installed_at ?? '',
    })
    setShowForm(true)
  }

  const captureGps = () => {
    if (!navigator.geolocation) return setError('Geolocation is not supported on this device.')
    setGpsLoading(true)
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setForm(f => ({
          ...f,
          gps_lat: pos.coords.latitude.toFixed(6),
          gps_lon: pos.coords.longitude.toFixed(6),
        }))
        setGpsLoading(false)
      },
      (err) => {
        setError(`GPS error: ${err.message}`)
        setGpsLoading(false)
      },
      { enableHighAccuracy: true, timeout: 10000 }
    )
  }

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    const payload = { ...form, site_id: Number(form.site_id) }
    if (payload.gps_lat === '') payload.gps_lat = null
    else payload.gps_lat = Number(payload.gps_lat)
    if (payload.gps_lon === '') payload.gps_lon = null
    else payload.gps_lon = Number(payload.gps_lon)
    if (payload.upstream_router_id === '') payload.upstream_router_id = null
    else payload.upstream_router_id = Number(payload.upstream_router_id)
    if (payload.power_chain_order === '') payload.power_chain_order = null
    else payload.power_chain_order = Number(payload.power_chain_order)
    if (payload.purchase_cost === '') payload.purchase_cost = null
    else payload.purchase_cost = Number(payload.purchase_cost)

    try {
      if (editing) await updateRouter(editing.id, payload)
      else await addRouter(payload)
      setShowForm(false)
      fetchRouters()
    } catch (err) {
      if (!editing && (!navigator.onLine || !err.response)) {
        saveQueue([...offlineQueue, payload])
        setShowForm(false)
        setNotice('Saved to offline queue — will sync automatically when back online.')
      } else {
        setError(err.response?.data?.detail || err.message)
      }
    }
  }

  const handlePhoto = async (e, id) => {
    const file = e.target.files[0]
    if (!file || !id) return
    await routerApi.uploadPhoto(id, file)
    fetchRouters()
  }

  const handleImportCsv = async (e) => {
    const file = e.target.files[0]
    if (!file) return
    const targetSite = activeSiteId || sites[0]?.id
    if (!targetSite) return setNotice('Create or select a site before importing CSV.')
    try {
      const res = await routerApi.importCsv(targetSite, file)
      setNotice(`CSV Import: ${res.created} created, ${res.updated} updated, ${res.skipped} skipped.`)
      fetchRouters()
      fetchSites()
    } catch (err) {
      setNotice(`Import failed: ${err.response?.data?.detail || err.message}`)
    }
    e.target.value = ''
  }

  const downloadBlob = (blob, filename) => {
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
    URL.revokeObjectURL(url)
  }

  const distinctPower = Array.from(new Set(routers.map(r => r.power_source).filter(Boolean)))

  return (
    <div className="p-4 md:p-6 space-y-4">
      <div className="flex flex-wrap gap-3 items-center justify-between">
        <h1 className="text-xl font-bold">Router Inventory</h1>
        <div className="flex flex-wrap gap-2">
          {routers.length > 0 && (
            <>
              <button onClick={() => setShowLabels(true)} className="btn-secondary flex items-center gap-1.5 text-xs">
                <QrCode size={14} /> QR Labels
              </button>
              <button onClick={async () => downloadBlob(await routerApi.exportCsv(activeSiteId), 'routers_inventory.csv')}
                className="btn-secondary flex items-center gap-1.5 text-xs">
                <Download size={14} /> CSV
              </button>
              <button onClick={async () => downloadBlob(await routerApi.exportKml(activeSiteId), 'network_inventory.kml')}
                className="btn-secondary flex items-center gap-1.5 text-xs">
                <Download size={14} /> KML
              </button>
            </>
          )}
          {canEdit && sites.length > 0 && (
            <label className="btn-secondary flex items-center gap-1.5 text-xs cursor-pointer">
              <FileUp size={14} /> Import CSV
              <input type="file" accept=".csv" className="hidden" onChange={handleImportCsv} />
            </label>
          )}
          {canEdit && (
            sites.length > 0 ? (
              <button className="btn-primary flex items-center gap-2 text-xs" onClick={openCreate}>
                <Plus size={15} /> Add Router
              </button>
            ) : (
              <Link to="/sites" className="btn-primary flex items-center gap-2 text-xs">
                <Plus size={15} /> Create a Site First
              </Link>
            )
          )}
        </div>
      </div>

      {offlineQueue.length > 0 && (
        <div className="bg-amber-950/40 border border-amber-700/60 rounded-xl px-4 py-2.5 flex items-center justify-between text-xs text-amber-200">
          <span className="flex items-center gap-2">
            <WifiOff size={14} /> {offlineQueue.length} router(s) queued offline waiting to sync.
          </span>
          <button onClick={syncOfflineQueue} className="btn-secondary py-1 px-3 text-xs flex items-center gap-1">
            <RefreshCw size={12} /> Sync Now
          </button>
        </div>
      )}

      {notice && (
        <div className="bg-sky-950/40 border border-sky-700/60 rounded-xl px-4 py-2 text-xs text-sky-200 flex items-center justify-between">
          <span>{notice}</span>
          <button onClick={() => setNotice(null)}><X size={14} /></button>
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap gap-2">
        <div className="relative flex-1 min-w-48">
          <Search size={14} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-500" />
          <input className="input pl-8" placeholder="Search name, tag, IP, BSSID…"
            value={filters.search} onChange={e => setFilter('search', e.target.value)} />
        </div>
        <input className="input w-36" placeholder="Building…"
          value={filters.building} onChange={e => setFilter('building', e.target.value)} />
        <select className="input w-36" value={filters.power_source} onChange={e => setFilter('power_source', e.target.value)}>
          <option value="">All Power</option>
          {distinctPower.map(o => <option key={o} value={o}>{o}</option>)}
        </select>
        <select className="input w-32" value={filters.status} onChange={e => setFilter('status', e.target.value)}>
          <option value="">All Status</option>
          {STATUS_OPTS.map(o => <option key={o} value={o}>{o}</option>)}
        </select>
      </div>

      {/* Table */}
      {loading ? (
        <div className="text-slate-400 py-8 text-center">Loading…</div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-sm">
            <thead className="bg-slate-900 text-slate-400 text-xs uppercase tracking-wide">
              <tr>
                {!activeSiteId && <th className="px-3 py-3 text-left font-medium">Site</th>}
                {['Tag', 'Name', 'Building', 'Floor/Pole', 'IP', 'BSSID 2.4G', 'Power', 'Status', ...(canEdit ? ['Actions'] : [])].map(h => (
                  <th key={h} className="px-3 py-3 text-left font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {filteredRouters.length === 0 && (
                <tr><td colSpan={activeSiteId ? 9 : 10} className="py-10 text-center text-slate-500">No routers found.</td></tr>
              )}
              {filteredRouters.map(r => (
                <tr key={r.id} className="hover:bg-slate-800/50 transition-colors">
                  {!activeSiteId && (
                    <td className="px-3 py-2.5 text-xs font-mono text-slate-400 whitespace-nowrap">{r.site_code || '—'}</td>
                  )}
                  <td className="px-3 py-2.5 font-mono text-sky-400 whitespace-nowrap">
                    <Link to={`/routers/${r.id}`} className="hover:underline">{r.tag_id}</Link>
                  </td>
                  <td className="px-3 py-2.5 whitespace-nowrap">{r.router_name}</td>
                  <td className="px-3 py-2.5 text-slate-400">{r.building || '—'}</td>
                  <td className="px-3 py-2.5 text-slate-400">{r.floor_or_pole || '—'}</td>
                  <td className="px-3 py-2.5 font-mono text-xs text-slate-300">{r.management_ip || '—'}</td>
                  <td className="px-3 py-2.5 font-mono text-xs text-slate-400">{r.bssid_2ghz || '—'}</td>
                  <td className="px-3 py-2.5 text-xs text-slate-300">{r.power_source}</td>
                  <td className="px-3 py-2.5"><StatusBadge status={r.status} /></td>
                  {canEdit && (
                    <td className="px-3 py-2.5">
                      <div className="flex gap-2 items-center">
                        <button onClick={() => openEdit(r)} className="text-slate-400 hover:text-sky-400"><Edit2 size={14}/></button>
                        <label className="text-slate-400 hover:text-green-400 cursor-pointer" title="Upload photo">
                          <Upload size={14}/>
                          <input type="file" accept="image/*" capture="environment" className="hidden" onChange={e => handlePhoto(e, r.id)} />
                        </label>
                        {isAdmin && (
                          <button onClick={() => deleteRouter(r.id)} className="text-slate-400 hover:text-red-400"><Trash2 size={14}/></button>
                        )}
                      </div>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {showLabels && <LabelSheetModal routers={routers} onClose={() => setShowLabels(false)} />}

      {/* Modal Form */}
      {showForm && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4" onClick={e => { if (e.target === e.currentTarget) setShowForm(false) }}>
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-2xl max-h-[90vh] overflow-y-auto p-6">
            <div className="flex items-center justify-between mb-5">
              <h2 className="font-bold text-lg">{editing ? 'Edit Router' : 'Add Router'}</h2>
              <button onClick={() => setShowForm(false)}><X size={18} className="text-slate-400"/></button>
            </div>
            {error && <div className="mb-3 text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">{error}</div>}
            <form onSubmit={submit} className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="md:col-span-2">
                <label className="label">Site *</label>
                <select className="input" required value={form.site_id}
                  onChange={e => {
                    const sid = e.target.value
                    setForm(f => ({ ...f, site_id: sid, tag_id: editing ? f.tag_id : suggestNextTag(sid) }))
                  }}>
                  <option value="">Select a site…</option>
                  {sites.map(s => <option key={s.id} value={s.id}>{s.code} · {s.name}</option>)}
                </select>
              </div>
              {[
                ['tag_id', 'Tag ID (e.g. SITE-001)', true],
                ['router_name', 'Router Name (e.g. BlockA-3F-02)', true],
                ['bssid_2ghz', 'BSSID 2.4GHz', false],
                ['management_ip', 'Management IP', false],
                ['building', 'Building / Landmark', false],
                ['floor_or_pole', 'Floor / Pole', false],
                ['hardware_model', 'Hardware Model', false],
                ['ssid', 'SSID (Wi-Fi Name)', false],
                ['power_chain_order', 'Power Chain Order #', false],
                ['purchase_cost', 'Asset Cost (for Valuation)', false],
                ['installed_at', 'Install Date (YYYY-MM-DD)', false],
              ].map(([key, label, req]) => (
                <div key={key}>
                  <label className="label">{label}{req && ' *'}</label>
                  <input className="input" required={req} value={form[key] || ''}
                    onChange={e => setForm(f => ({ ...f, [key]: e.target.value }))} />
                </div>
              ))}

              <div className="md:col-span-2 grid grid-cols-1 sm:grid-cols-3 gap-3 items-end">
                <div>
                  <label className="label">GPS Latitude</label>
                  <input className="input" value={form.gps_lat || ''}
                    onChange={e => setForm(f => ({ ...f, gps_lat: e.target.value }))} />
                </div>
                <div>
                  <label className="label">GPS Longitude</label>
                  <input className="input" value={form.gps_lon || ''}
                    onChange={e => setForm(f => ({ ...f, gps_lon: e.target.value }))} />
                </div>
                <button type="button" onClick={captureGps} disabled={gpsLoading}
                  className="btn-secondary flex items-center justify-center gap-1.5 text-xs py-2">
                  <MapPin size={14} className="text-sky-400" /> {gpsLoading ? 'Locating…' : 'Use My GPS'}
                </button>
              </div>

              <div>
                <label className="label">Power Source</label>
                <input className="input" list="power-suggestions" value={form.power_source || ''}
                  onChange={e => setForm(f => ({ ...f, power_source: e.target.value }))} />
                <datalist id="power-suggestions">
                  {POWER_SUGGESTIONS.map(o => <option key={o} value={o} />)}
                </datalist>
              </div>
              <div>
                <label className="label">Upstream Router</label>
                <select className="input" value={form.upstream_router_id || ''}
                  onChange={e => setForm(f => ({ ...f, upstream_router_id: e.target.value }))}>
                  <option value="">None (root)</option>
                  {routers
                    .filter(r => (!editing || r.id !== editing.id) && (!form.site_id || r.site_id === Number(form.site_id)))
                    .map(r => (
                      <option key={r.id} value={r.id}>{r.router_name} ({r.tag_id})</option>
                    ))}
                </select>
              </div>
              <div className="md:col-span-2">
                <label className="label">Notes</label>
                <textarea className="input h-20 resize-none" value={form.notes || ''}
                  onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} />
              </div>
              <div className="md:col-span-2 flex gap-3 justify-end pt-2">
                <button type="button" className="btn-secondary" onClick={() => setShowForm(false)}>Cancel</button>
                <button type="submit" className="btn-primary">{editing ? 'Save Changes' : 'Create Router'}</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
