import { useEffect, useState } from 'react'
import { adminApi } from '../services/api'
import { useAuthStore } from '../store/authStore'
import { Crown, RefreshCw, DollarSign, Users, Wifi, CheckCircle, Ban, Play, X, MailCheck } from 'lucide-react'

const PLANS = ['TRIAL', 'STARTER', 'PRO', 'ENTERPRISE']

export default function SuperAdmin() {
  const { user } = useAuthStore()
  const [overview, setOverview] = useState(null)
  const [tenants, setTenants] = useState([])
  const [payments, setPayments] = useState([])
  const [tab, setTab] = useState('tenants') // 'tenants' | 'payments'
  const [renewTarget, setRenewTarget] = useState(null)
  const [renewForm, setRenewForm] = useState({
    plan: 'PRO', days_added: 30, amount: 3000, currency: 'KES', payment_method: 'M-Pesa', reference: '', notes: ''
  })
  const [msg, setMsg] = useState(null)

  const loadAll = async () => {
    const [ov, ts, ps] = await Promise.all([
      adminApi.overview(),
      adminApi.tenants(),
      adminApi.payments(),
    ])
    setOverview(ov)
    setTenants(ts)
    setPayments(ps)
  }

  useEffect(() => { loadAll().catch(() => {}) }, [])

  if (user?.role !== 'SUPER_ADMIN') {
    return <div className="p-6 text-slate-400">Super-Admin access required.</div>
  }

  const submitRenew = async (e) => {
    e.preventDefault()
    await adminApi.renewTenant(renewTarget.id, {
      ...renewForm,
      days_added: Number(renewForm.days_added),
      amount: Number(renewForm.amount),
    })
    setMsg(`Renewed ${renewTarget.name} for ${renewForm.days_added} days.`)
    setRenewTarget(null)
    loadAll()
  }

  const toggleSuspend = async (t) => {
    const nextStatus = t.status === 'SUSPENDED' ? 'ACTIVE' : 'SUSPENDED'
    await adminApi.updateTenant(t.id, { status: nextStatus })
    loadAll()
  }

  const verifyOwner = async (t) => {
    await adminApi.updateTenant(t.id, { verify_owner_email: true })
    setMsg(`Manually verified email for ${t.name}.`)
    loadAll()
  }

  return (
    <div className="p-4 md:p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <Crown size={20} className="text-amber-400" /> Vendor Super-Admin Console
          </h1>
          <p className="text-sm text-slate-400">Monitor all reseller tenants, manage subscriptions, and track purchases</p>
        </div>
        <button onClick={loadAll} className="btn-secondary text-xs flex items-center gap-1.5">
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {msg && (
        <div className="bg-green-950/40 border border-green-800 rounded-xl px-4 py-2 text-xs text-green-300 flex items-center justify-between">
          <span>{msg}</span>
          <button onClick={() => setMsg(null)}><X size={14} /></button>
        </div>
      )}

      {/* KPI Cards */}
      {overview && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="card">
            <div className="text-xs text-slate-400 flex items-center gap-1"><Users size={13}/>Resellers</div>
            <div className="text-2xl font-bold mt-1">{overview.total_tenants}</div>
            <div className="text-[11px] text-slate-500">{overview.active_tenants} active · {overview.expired_or_suspended} expired/susp.</div>
          </div>
          <div className="card">
            <div className="text-xs text-slate-400 flex items-center gap-1"><DollarSign size={13}/>Total Revenue</div>
            <div className="text-2xl font-bold mt-1 text-green-400">{overview.total_revenue.toLocaleString()}</div>
            <div className="text-[11px] text-slate-500">{overview.expiring_soon_7d} expiring in 7d</div>
          </div>
          <div className="card">
            <div className="text-xs text-slate-400 flex items-center gap-1"><Wifi size={13}/>All Routers</div>
            <div className="text-2xl font-bold mt-1">{overview.total_routers}</div>
            <div className="text-[11px] text-slate-500">Across {overview.total_sites} sites</div>
          </div>
          <div className="card">
            <div className="text-xs text-slate-400">Online Now</div>
            <div className="text-2xl font-bold mt-1 text-sky-400">{overview.online_routers}</div>
            <div className="text-[11px] text-slate-500">Global fleet health</div>
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-2">
        <button onClick={() => setTab('tenants')}
          className={`px-4 py-2 rounded-lg text-xs font-medium ${tab === 'tenants' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-400'}`}>
          Resellers &amp; Subscriptions ({tenants.length})
        </button>
        <button onClick={() => setTab('payments')}
          className={`px-4 py-2 rounded-lg text-xs font-medium ${tab === 'payments' ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-400'}`}>
          Purchases &amp; Renewals ({payments.length})
        </button>
      </div>

      {tab === 'tenants' ? (
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-sm">
            <thead className="bg-slate-900 text-slate-400 text-xs uppercase">
              <tr>
                {['Reseller', 'Plan', 'Status', 'Sites', 'Routers (Online)', 'Expires', 'Actions'].map(h => (
                  <th key={h} className="px-3 py-3 text-left font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {tenants.map(t => (
                <tr key={t.id} className="hover:bg-slate-800/40">
                  <td className="px-3 py-3">
                    <div className="font-semibold">{t.name}</div>
                    <div className="text-xs text-slate-400">{t.owner_email || '—'} {t.owner_phone ? `· ${t.owner_phone}` : ''}</div>
                  </td>
                  <td className="px-3 py-3 text-xs font-mono text-sky-300">{t.plan}</td>
                  <td className="px-3 py-3">
                    <span className={`px-2 py-0.5 rounded text-xs font-semibold ${
                      t.status === 'ACTIVE' ? 'bg-green-900/50 text-green-300' :
                      t.status === 'EXPIRED' ? 'bg-amber-900/50 text-amber-300' :
                      'bg-red-900/50 text-red-300'
                    }`}>{t.status}</span>
                  </td>
                  <td className="px-3 py-3 text-xs">{t.site_count} / {t.max_sites}</td>
                  <td className="px-3 py-3 text-xs">
                    {t.router_count} / {t.max_routers} <span className="text-green-400">({t.online_count} on)</span>
                  </td>
                  <td className="px-3 py-3 text-xs text-slate-400">
                    {t.expires_at ? new Date(t.expires_at).toLocaleDateString() : 'Never'}
                  </td>
                  <td className="px-3 py-3">
                    <div className="flex gap-2 items-center">
                      <button onClick={() => {
                        setRenewForm(f => ({ ...f, plan: t.plan === 'TRIAL' ? 'PRO' : t.plan }))
                        setRenewTarget(t)
                      }} className="btn-primary py-1 px-2.5 text-xs flex items-center gap-1">
                        <CheckCircle size={12} /> Renew
                      </button>
                      {t.has_unverified_owner && (
                        <button onClick={() => verifyOwner(t)} title="Verify email manually"
                          className="btn-secondary py-1 px-2 text-xs flex items-center gap-1 text-amber-300">
                          <MailCheck size={12} /> Verify
                        </button>
                      )}
                      <button onClick={() => toggleSuspend(t)} title={t.status === 'SUSPENDED' ? 'Reactivate' : 'Suspend'}
                        className="btn-secondary py-1 px-2 text-xs">
                        {t.status === 'SUSPENDED' ? <Play size={12} className="text-green-400" /> : <Ban size={12} className="text-red-400" />}
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-sm">
            <thead className="bg-slate-900 text-slate-400 text-xs uppercase">
              <tr>
                {['Date', 'Reseller', 'Plan', 'Amount', 'Method', 'Reference', 'Days Added'].map(h => (
                  <th key={h} className="px-3 py-3 text-left font-medium">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800">
              {payments.length === 0 && (
                <tr><td colSpan={7} className="py-8 text-center text-slate-500">No purchases recorded yet.</td></tr>
              )}
              {payments.map(p => (
                <tr key={p.id} className="hover:bg-slate-800/40 text-xs">
                  <td className="px-3 py-2.5 text-slate-400">{new Date(p.created_at).toLocaleString()}</td>
                  <td className="px-3 py-2.5 font-medium">{p.organization_name}</td>
                  <td className="px-3 py-2.5 font-mono text-sky-400">{p.plan}</td>
                  <td className="px-3 py-2.5 font-semibold text-green-400">{p.currency} {p.amount.toLocaleString()}</td>
                  <td className="px-3 py-2.5">{p.payment_method}</td>
                  <td className="px-3 py-2.5 font-mono text-slate-400">{p.reference || '—'}</td>
                  <td className="px-3 py-2.5">+{p.days_added} days</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {renewTarget && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
          onClick={e => { if (e.target === e.currentTarget) setRenewTarget(null) }}>
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-md p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-bold text-base">Renew / Upgrade: {renewTarget.name}</h2>
              <button onClick={() => setRenewTarget(null)}><X size={18} className="text-slate-400" /></button>
            </div>
            <form onSubmit={submitRenew} className="space-y-3">
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="label">Plan Tier</label>
                  <select className="input" value={renewForm.plan} onChange={e => setRenewForm(f => ({ ...f, plan: e.target.value }))}>
                    {PLANS.map(p => <option key={p} value={p}>{p}</option>)}
                  </select>
                </div>
                <div>
                  <label className="label">Days to Add</label>
                  <input className="input" type="number" min={1} required value={renewForm.days_added}
                    onChange={e => setRenewForm(f => ({ ...f, days_added: e.target.value }))} />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="label">Amount Paid</label>
                  <input className="input" type="number" step="any" required value={renewForm.amount}
                    onChange={e => setRenewForm(f => ({ ...f, amount: e.target.value }))} />
                </div>
                <div>
                  <label className="label">Method</label>
                  <select className="input" value={renewForm.payment_method}
                    onChange={e => setRenewForm(f => ({ ...f, payment_method: e.target.value }))}>
                    <option value="M-Pesa">M-Pesa</option>
                    <option value="Bank">Bank Transfer</option>
                    <option value="Cash">Cash</option>
                    <option value="Card">Card</option>
                  </select>
                </div>
              </div>
              <div>
                <label className="label">Payment Reference (e.g. M-Pesa Code)</label>
                <input className="input" placeholder="SH12AB34CD" value={renewForm.reference}
                  onChange={e => setRenewForm(f => ({ ...f, reference: e.target.value }))} />
              </div>
              <div className="flex gap-2 justify-end pt-2">
                <button type="button" className="btn-secondary text-xs" onClick={() => setRenewTarget(null)}>Cancel</button>
                <button type="submit" className="btn-primary text-xs">Confirm Renewal</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}

