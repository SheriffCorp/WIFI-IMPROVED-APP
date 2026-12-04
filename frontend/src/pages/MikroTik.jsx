import { useState } from 'react'
import { mikrotikApi } from '../services/api'
import { useRouterStore } from '../store/routerStore'
import { Wrench, Upload, Download, CheckCircle, RefreshCw, ArrowRightLeft } from 'lucide-react'

export default function MikroTik() {
  const { sites, activeSiteId, fetchRouters } = useRouterStore()
  const [selectedSiteId, setSelectedSiteId] = useState(activeSiteId || '')
  const [arpDump, setArpDump] = useState('')
  const [dhcpDump, setDhcpDump] = useState('')
  const [result, setResult] = useState(null)
  const [syncMsg, setSyncMsg] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const targetSiteId = Number(selectedSiteId || activeSiteId || sites[0]?.id || 0)

  const handleParse = async (e) => {
    e.preventDefault()
    setLoading(true)
    setError(null)
    setSyncMsg(null)
    try {
      const data = await mikrotikApi.parse(arpDump, dhcpDump)
      setResult(data)
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleLiveSync = async () => {
    if (!targetSiteId) return setError('Select a site first.')
    setLoading(true)
    setError(null)
    setSyncMsg(null)
    try {
      const data = await mikrotikApi.syncLive(targetSiteId)
      setResult(data)
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  const handleReconcileToInventory = async () => {
    if (!targetSiteId || !result?.records?.length) return
    setLoading(true)
    setError(null)
    try {
      const res = await mikrotikApi.reconcileIps(targetSiteId, result.records)
      setSyncMsg(`Updated management IP on ${res.updated_count} router(s)${res.updated_tags.length ? `: ${res.updated_tags.join(', ')}` : ''}.`)
      fetchRouters()
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    } finally {
      setLoading(false)
    }
  }

  const downloadCsv = () => {
    if (!result?.csv) return
    const blob = new Blob([result.csv], { type: 'text/csv;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'mikrotik_reconciled.csv'
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="p-4 md:p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Wrench size={20} className="text-sky-400" /> MikroTik ARP &amp; DHCP Reconciliation
          </h1>
          <p className="text-sm text-slate-400 mt-1">
            Sync directly via RouterOS API or paste exports from <code className="text-sky-300">/ip arp print</code> and{' '}
            <code className="text-sky-300">/ip dhcp-server lease print</code>.
          </p>
        </div>

        <div className="flex items-center gap-2 flex-wrap">
          <select
            className="input w-48 text-xs"
            value={targetSiteId || ''}
            onChange={(e) => setSelectedSiteId(e.target.value)}
          >
            <option value="">Select site…</option>
            {sites.map(s => (
              <option key={s.id} value={s.id}>{s.code} · {s.name}</option>
            ))}
          </select>
          <button
            type="button"
            onClick={handleLiveSync}
            disabled={loading || !targetSiteId}
            className="btn-primary flex items-center gap-2 text-xs"
          >
            <RefreshCw size={14} className={loading ? 'animate-spin' : ''} /> Live API Sync
          </button>
        </div>
      </div>

      <form onSubmit={handleParse} className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card space-y-2">
          <label className="label">ARP Table Export (<code>/ip arp print</code>)</label>
          <textarea
            className="input h-44 font-mono text-xs resize-y"
            placeholder="0 D 192.168.88.10 AA:BB:CC:DD:EE:FF bridge"
            value={arpDump}
            onChange={(e) => setArpDump(e.target.value)}
          />
        </div>

        <div className="card space-y-2">
          <label className="label">DHCP Leases Export (<code>/ip dhcp-server lease print</code>)</label>
          <textarea
            className="input h-44 font-mono text-xs resize-y"
            placeholder="0 D 192.168.88.10 AA:BB:CC:DD:EE:FF hostname=AP-01"
            value={dhcpDump}
            onChange={(e) => setDhcpDump(e.target.value)}
          />
        </div>

        <div className="lg:col-span-2 flex flex-wrap items-center gap-3">
          <button type="submit" className="btn-secondary flex items-center gap-2" disabled={loading}>
            <Upload size={15} /> {loading ? 'Working…' : 'Parse Pasted Text'}
          </button>
          {error && <span className="text-sm text-red-400">{error}</span>}
          {syncMsg && <span className="text-sm text-green-400">{syncMsg}</span>}
        </div>
      </form>

      {result && (
        <div className="card space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-4 text-sm">
              <span className="flex items-center gap-1.5 text-green-400 font-medium">
                <CheckCircle size={16} /> Reconciled {result.merged_count} unique MACs
              </span>
              <span className="text-slate-400">ARP: {result.arp_count}</span>
              <span className="text-slate-400">DHCP: {result.dhcp_count}</span>
            </div>
            <div className="flex gap-2">
              {targetSiteId > 0 && result.records.length > 0 && (
                <button onClick={handleReconcileToInventory} disabled={loading} className="btn-primary flex items-center gap-2 text-xs">
                  <ArrowRightLeft size={14} /> Sync IPs to Inventory
                </button>
              )}
              {result.csv && (
                <button onClick={downloadCsv} className="btn-secondary flex items-center gap-2 text-xs">
                  <Download size={14} /> Export CSV
                </button>
              )}
            </div>
          </div>

          {result.records.length > 0 ? (
            <div className="overflow-x-auto rounded-lg border border-slate-800 max-h-96">
              <table className="w-full text-sm">
                <thead className="bg-slate-950 text-slate-400 text-xs uppercase sticky top-0">
                  <tr>
                    <th className="px-3 py-2 text-left">MAC Address</th>
                    <th className="px-3 py-2 text-left">IP Address</th>
                    <th className="px-3 py-2 text-left">Interface</th>
                    <th className="px-3 py-2 text-left">Hostname</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {result.records.map((rec, i) => (
                    <tr key={i} className="hover:bg-slate-800/40">
                      <td className="px-3 py-2 font-mono text-xs text-sky-400">{rec.mac}</td>
                      <td className="px-3 py-2 font-mono text-xs">{rec.ip}</td>
                      <td className="px-3 py-2 text-slate-400 text-xs">{rec.interface || '—'}</td>
                      <td className="px-3 py-2 text-slate-300 text-xs">{rec.hostname || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="text-sm text-slate-400">No matching ARP or DHCP entries found.</p>
          )}
        </div>
      )}
    </div>
  )
}
