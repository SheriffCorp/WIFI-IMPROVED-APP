import { useEffect, useState } from 'react'
import { useRouterStore } from '../store/routerStore'
import { useAuthStore } from '../store/authStore'
import { siteApi } from '../services/api'
import { Globe, Plus, Edit2, Trash2, X, Wifi, Router as RouterIcon, Cpu, Download } from 'lucide-react'

const EMPTY = {
  name: '', code: '', location: '', uplink_provider: '',
  uplink_mbps: '', default_lat: '', default_lon: '',
  mikrotik_host: '', mikrotik_port: '8728', mikrotik_user: '', mikrotik_password: '',
  notes: ''
}

export default function Sites() {
  const { sites, fetchSites, addSite, updateSite, deleteSite, setActiveSite, activeSiteId } = useRouterStore()
  const { user } = useAuthStore()
  const isAdmin = user?.role === 'ADMIN' || user?.role === 'SUPER_ADMIN'

  const [showForm, setShowForm] = useState(false)
  const [editing, setEditing] = useState(null)
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState(null)
  const [agentModal, setAgentModal] = useState(null)

  const handleAgentSetup = async (s) => {
    const res = await siteApi.generateAgentToken(s.id)
    setAgentModal({ site: s, token: res.agent_token })
    fetchSites()
  }

  const downloadScript = async (s) => {
    const blob = await siteApi.downloadAgentScript(s.id)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `site_agent_${s.code.toLowerCase()}.py`
    a.click()
    URL.revokeObjectURL(url)
  }

  useEffect(() => { fetchSites() }, [])

  const openCreate = () => { setEditing(null); setForm(EMPTY); setError(null); setShowForm(true) }
  const openEdit = (s) => {
    setEditing(s)
    setError(null)
    setForm({
      ...EMPTY,
      ...s,
      uplink_mbps: s.uplink_mbps ?? '',
      default_lat: s.default_lat ?? '',
      default_lon: s.default_lon ?? '',
      mikrotik_port: s.mikrotik_port ?? '8728',
      mikrotik_password: '',
    })
    setShowForm(true)
  }

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    const payload = { ...form }
    if (payload.uplink_mbps === '') payload.uplink_mbps = null
    else payload.uplink_mbps = Number(payload.uplink_mbps)
    if (payload.default_lat === '') payload.default_lat = null
    else payload.default_lat = Number(payload.default_lat)
    if (payload.default_lon === '') payload.default_lon = null
    else payload.default_lon = Number(payload.default_lon)
    if (payload.mikrotik_port === '') payload.mikrotik_port = null
    else payload.mikrotik_port = Number(payload.mikrotik_port)
    if (editing && !payload.mikrotik_password) delete payload.mikrotik_password

    try {
      if (editing) await updateSite(editing.id, payload)
      else await addSite(payload)
      setShowForm(false)
      fetchSites()
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    }
  }

  return (
    <div className="p-4 md:p-6 space-y-6">
      <div className="flex flex-wrap gap-3 items-center justify-between">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Globe size={20} className="text-sky-400" /> Sites &amp; Networks
          </h1>
          <p className="text-sm text-slate-400">Manage multiple deployments, uplinks, and MikroTik gateways</p>
        </div>
        {isAdmin && (
          <button className="btn-primary flex items-center gap-2" onClick={openCreate}>
            <Plus size={15} /> Add Site
          </button>
        )}
      </div>

      {sites.length === 0 ? (
        <div className="card text-center py-12 space-y-3">
          <Globe size={36} className="mx-auto text-slate-600" />
          <div className="font-semibold text-slate-300">No sites configured yet</div>
          <p className="text-sm text-slate-500">Create your first site to start adding routers.</p>
          {isAdmin && (
            <button className="btn-primary inline-flex items-center gap-2" onClick={openCreate}>
              <Plus size={15} /> Create First Site
            </button>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {sites.map(s => {
            const isActive = activeSiteId === s.id
            return (
              <div key={s.id} className={`card flex flex-col justify-between gap-4 ${isActive ? 'ring-2 ring-sky-500' : ''}`}>
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="text-[11px] font-mono bg-sky-900/60 text-sky-300 px-2 py-0.5 rounded">{s.code}</span>
                        {s.has_mikrotik_creds && (
                          <span className="text-[10px] bg-green-900/50 text-green-300 px-1.5 py-0.5 rounded flex items-center gap-1">
                            <RouterIcon size={10} /> API Ready
                          </span>
                        )}
                      </div>
                      <h2 className="font-bold text-base mt-1.5">{s.name}</h2>
                      {s.location && <p className="text-xs text-slate-400">{s.location}</p>}
                    </div>
                    {isAdmin && (
                      <div className="flex gap-2">
                        <button onClick={() => openEdit(s)} className="text-slate-400 hover:text-sky-400"><Edit2 size={14} /></button>
                        <button onClick={() => { if (confirm(`Delete site "${s.name}" and all its routers?`)) deleteSite(s.id) }}
                          className="text-slate-400 hover:text-red-400"><Trash2 size={14} /></button>
                      </div>
                    )}
                  </div>

                  <div className="mt-4 grid grid-cols-2 gap-2 text-xs text-slate-400">
                    <div className="bg-slate-950/60 rounded-lg p-2">
                      <div className="text-slate-500">Routers</div>
                      <div className="text-sm font-bold text-slate-200 flex items-center gap-1">
                        <Wifi size={12} className="text-sky-400" /> {s.router_count} ({s.online_count} online)
                      </div>
                    </div>
                    <div className="bg-slate-950/60 rounded-lg p-2">
                      <div className="text-slate-500">Uplink</div>
                      <div className="text-sm font-bold text-slate-200 truncate">
                        {s.uplink_provider || '—'} {s.uplink_mbps ? `· ${s.uplink_mbps} Mbps` : ''}
                      </div>
                    </div>
                  </div>
                </div>

                <div className="flex gap-2">
                  <button
                    onClick={() => setActiveSite(isActive ? null : s.id)}
                    className={`${isActive ? 'btn-secondary' : 'btn-primary'} flex-1 text-xs`}
                  >
                    {isActive ? 'Focused (Click for All)' : 'Focus Site'}
                  </button>
                  {isAdmin && (
                    <button onClick={() => handleAgentSetup(s)} title="Remote Site Poller Agent"
                      className="btn-secondary text-xs px-2.5 flex items-center gap-1">
                      <Cpu size={13} /> Agent
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}

      {showForm && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
          onClick={e => { if (e.target === e.currentTarget) setShowForm(false) }}>
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-xl max-h-[90vh] overflow-y-auto p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-bold text-lg">{editing ? 'Edit Site' : 'Add Site'}</h2>
              <button onClick={() => setShowForm(false)}><X size={18} className="text-slate-400" /></button>
            </div>
            {error && <div className="mb-3 text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">{error}</div>}
            <form onSubmit={submit} className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="label">Site Name *</label>
                <input className="input" required placeholder="e.g. North Campus"
                  value={form.name} onChange={e => setForm(f => ({ ...f, name: e.target.value }))} />
              </div>
              <div>
                <label className="label">Site Code / Tag Prefix *</label>
                <input className="input uppercase" required maxLength={16} placeholder="e.g. NC"
                  value={form.code} onChange={e => setForm(f => ({ ...f, code: e.target.value.toUpperCase() }))} />
              </div>
              <div className="md:col-span-2">
                <label className="label">Location / Address</label>
                <input className="input" placeholder="City, Region, or Street"
                  value={form.location || ''} onChange={e => setForm(f => ({ ...f, location: e.target.value }))} />
              </div>
              <div>
                <label className="label">Uplink ISP / Provider</label>
                <input className="input" placeholder="e.g. Fibre ISP"
                  value={form.uplink_provider || ''} onChange={e => setForm(f => ({ ...f, uplink_provider: e.target.value }))} />
              </div>
              <div>
                <label className="label">Uplink Capacity (Mbps)</label>
                <input className="input" type="number" placeholder="300"
                  value={form.uplink_mbps} onChange={e => setForm(f => ({ ...f, uplink_mbps: e.target.value }))} />
              </div>
              <div>
                <label className="label">Default Map Latitude</label>
                <input className="input" type="number" step="any" placeholder="-1.2921"
                  value={form.default_lat} onChange={e => setForm(f => ({ ...f, default_lat: e.target.value }))} />
              </div>
              <div>
                <label className="label">Default Map Longitude</label>
                <input className="input" type="number" step="any" placeholder="36.8219"
                  value={form.default_lon} onChange={e => setForm(f => ({ ...f, default_lon: e.target.value }))} />
              </div>

              <div className="md:col-span-2 border-t border-slate-800 pt-3 mt-1">
                <div className="text-xs font-semibold text-slate-300 mb-2">MikroTik RouterOS API (Optional)</div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <div>
                    <label className="label">Gateway IP / Host</label>
                    <input className="input" placeholder="192.168.88.1"
                      value={form.mikrotik_host || ''} onChange={e => setForm(f => ({ ...f, mikrotik_host: e.target.value }))} />
                  </div>
                  <div>
                    <label className="label">API Port (8728, or 80/443 REST)</label>
                    <input className="input" type="number" placeholder="8728"
                      value={form.mikrotik_port} onChange={e => setForm(f => ({ ...f, mikrotik_port: e.target.value }))} />
                  </div>
                  <div>
                    <label className="label">API Username</label>
                    <input className="input" placeholder="admin"
                      value={form.mikrotik_user || ''} onChange={e => setForm(f => ({ ...f, mikrotik_user: e.target.value }))} />
                  </div>
                  <div>
                    <label className="label">API Password {editing && '(leave blank to keep)'}</label>
                    <input className="input" type="password" placeholder="••••••••"
                      value={form.mikrotik_password || ''} onChange={e => setForm(f => ({ ...f, mikrotik_password: e.target.value }))} />
                  </div>
                </div>
              </div>

              <div className="md:col-span-2">
                <label className="label">Notes</label>
                <textarea className="input h-20 resize-none" value={form.notes || ''}
                  onChange={e => setForm(f => ({ ...f, notes: e.target.value }))} />
              </div>
              <div className="md:col-span-2 flex gap-3 justify-end pt-2">
                <button type="button" className="btn-secondary" onClick={() => setShowForm(false)}>Cancel</button>
                <button type="submit" className="btn-primary">{editing ? 'Save Changes' : 'Create Site'}</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {agentModal && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
          onClick={e => { if (e.target === e.currentTarget) setAgentModal(null) }}>
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-lg p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-base flex items-center gap-2">
                <Cpu size={16} className="text-sky-400" /> Remote Site Agent: {agentModal.site.name}
              </h2>
              <button onClick={() => setAgentModal(null)}><X size={18} className="text-slate-400" /></button>
            </div>
            <p className="text-xs text-slate-300 leading-relaxed">
              Run this lightweight Python script on any Raspberry Pi, Linux box, or PC inside this site&apos;s LAN so your cloud app can monitor private <code className="text-sky-300">192.168.x.x</code> routers over HTTPS.
            </p>
            <div>
              <label className="label">Agent Token (already embedded in downloaded script)</label>
              <input className="input font-mono text-xs" readOnly value={agentModal.token} />
            </div>
            <div className="flex gap-2 justify-end pt-1">
              <button onClick={() => downloadScript(agentModal.site)} className="btn-primary text-xs flex items-center gap-1.5">
                <Download size={14} /> Download site_agent_{agentModal.site.code.toLowerCase()}.py
              </button>
              <button onClick={() => setAgentModal(null)} className="btn-secondary text-xs">Close</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
