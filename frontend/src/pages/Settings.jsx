import { useEffect, useState } from 'react'
import { settingsApi } from '../services/api'
import { useAuthStore } from '../store/authStore'
import { Sliders, Send, Save, CheckCircle, Mail, MessageSquare, Phone, Webhook } from 'lucide-react'

function StatusPill({ active }) {
  return (
    <span className={`text-[11px] px-2 py-0.5 rounded ${active ? 'bg-green-900/50 text-green-300' : 'bg-slate-800 text-slate-400'}`}>
      {active ? 'Configured' : 'Not Configured'}
    </span>
  )
}

export default function Settings() {
  const { user } = useAuthStore()
  const [form, setForm] = useState({
    brand_name: '',
    support_phone: '',
    support_email: '',
    ping_interval_seconds: 60,
    telegram_bot_token: '',
    telegram_chat_id: '',
    smtp_host: '',
    smtp_port: 587,
    smtp_user: '',
    smtp_password: '',
    alert_emails: '',
    sms_provider: '',
    sms_username: '',
    sms_api_key: '',
    sms_sender_id: '',
    alert_phones: '',
    whatsapp_provider: '',
    whatsapp_phone_id: '',
    whatsapp_token: '',
    whatsapp_to: '',
    webhook_url: '',
  })
  const [status, setStatus] = useState({
    telegram: false, email: false, sms: false, whatsapp: false, webhook: false,
  })
  const [msg, setMsg] = useState(null)
  const [saving, setSaving] = useState(false)

  const applyResponse = (d) => {
    setForm(f => ({
      ...f,
      brand_name: d.brand_name || '',
      support_phone: d.support_phone || '',
      support_email: d.support_email || '',
      ping_interval_seconds: d.ping_interval_seconds || 60,
      telegram_bot_token: '',
      telegram_chat_id: d.telegram_chat_id || '',
      smtp_host: d.smtp_host || '',
      smtp_port: d.smtp_port || 587,
      smtp_user: d.smtp_user || '',
      smtp_password: '',
      alert_emails: d.alert_emails || '',
      sms_provider: d.sms_provider || '',
      sms_username: d.sms_username || '',
      sms_api_key: '',
      sms_sender_id: d.sms_sender_id || '',
      alert_phones: d.alert_phones || '',
      whatsapp_provider: d.whatsapp_provider || '',
      whatsapp_phone_id: d.whatsapp_phone_id || '',
      whatsapp_token: '',
      whatsapp_to: d.whatsapp_to || '',
      webhook_url: d.webhook_url || '',
    }))
    setStatus({
      telegram: d.has_telegram_configured,
      email: d.has_email_configured,
      sms: d.has_sms_configured,
      whatsapp: d.has_whatsapp_configured,
      webhook: d.has_webhook_configured,
    })
  }

  useEffect(() => {
    settingsApi.get().then(applyResponse).catch(() => {})
  }, [])

  if (user?.role !== 'ADMIN' && user?.role !== 'SUPER_ADMIN') {
    return <div className="p-6 text-slate-400">Admin access required to manage system settings.</div>
  }

  const save = async (e) => {
    e.preventDefault()
    setSaving(true)
    setMsg(null)
    try {
      const res = await settingsApi.update({
        ...form,
        ping_interval_seconds: Number(form.ping_interval_seconds) || 60,
        smtp_port: Number(form.smtp_port) || 587,
      })
      applyResponse(res)
      setMsg({ ok: true, text: 'Settings saved!' })
      window.dispatchEvent(new Event('brand-updated'))
    } catch (err) {
      setMsg({ ok: false, text: err.response?.data?.detail || err.message })
    } finally {
      setSaving(false)
    }
  }

  const sendTest = async (channel) => {
    setMsg(null)
    try {
      const res = await settingsApi.testChannel(channel)
      setMsg({ ok: true, text: res.message })
    } catch (err) {
      setMsg({ ok: false, text: err.response?.data?.detail || err.message })
    }
  }

  return (
    <div className="p-4 md:p-6 max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-bold flex items-center gap-2">
          <Sliders size={20} className="text-sky-400" /> White-Label &amp; Alert Channels
        </h1>
        <p className="text-sm text-slate-400">
          Configure company branding and multi-channel outage alerts (Telegram, Email, SMS, WhatsApp, Webhooks)
        </p>
      </div>

      {msg && (
        <div className={`rounded-xl p-3 text-xs border flex items-center gap-2 ${
          msg.ok ? 'bg-green-950/40 border-green-800 text-green-300' : 'bg-red-950/40 border-red-800 text-red-400'
        }`}>
          <CheckCircle size={14} /> {msg.text}
        </div>
      )}

      <form onSubmit={save} className="space-y-5">
        {/* Branding */}
        <div className="card space-y-4">
          <h2 className="text-sm font-semibold text-slate-300">Company / ISP Branding</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="sm:col-span-2">
              <label className="label">Brand / Company Name</label>
              <input className="input" required value={form.brand_name}
                onChange={e => setForm(f => ({ ...f, brand_name: e.target.value }))} />
            </div>
            <div>
              <label className="label">Support Phone</label>
              <input className="input" placeholder="+254 700 000 000" value={form.support_phone}
                onChange={e => setForm(f => ({ ...f, support_phone: e.target.value }))} />
            </div>
            <div>
              <label className="label">Support Email</label>
              <input className="input" type="email" placeholder="noc@yourisp.com" value={form.support_email}
                onChange={e => setForm(f => ({ ...f, support_email: e.target.value }))} />
            </div>
            <div>
              <label className="label">Ping Poll Interval (seconds)</label>
              <input className="input w-40" type="number" min={15} max={3600}
                value={form.ping_interval_seconds} onChange={e => setForm(f => ({ ...f, ping_interval_seconds: e.target.value }))} />
            </div>
          </div>
        </div>

        {/* Telegram */}
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
              <Send size={14} className="text-sky-400" /> Telegram Alerts
            </h2>
            <div className="flex items-center gap-2">
              <StatusPill active={status.telegram} />
              <button type="button" onClick={() => sendTest('telegram')} className="btn-secondary py-1 px-2.5 text-xs">Test</button>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="label">Bot Token {status.telegram && '(leave blank to keep)'}</label>
              <input className="input" type="password" placeholder="123456:ABC-DEF..."
                value={form.telegram_bot_token} onChange={e => setForm(f => ({ ...f, telegram_bot_token: e.target.value }))} />
            </div>
            <div>
              <label className="label">Chat ID</label>
              <input className="input" placeholder="-1001234567890"
                value={form.telegram_chat_id} onChange={e => setForm(f => ({ ...f, telegram_chat_id: e.target.value }))} />
            </div>
          </div>
        </div>

        {/* Email SMTP */}
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
              <Mail size={14} className="text-sky-400" /> Email (SMTP) Alerts
            </h2>
            <div className="flex items-center gap-2">
              <StatusPill active={status.email} />
              <button type="button" onClick={() => sendTest('email')} className="btn-secondary py-1 px-2.5 text-xs">Test</button>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="label">SMTP Host</label>
              <input className="input" placeholder="smtp.gmail.com"
                value={form.smtp_host} onChange={e => setForm(f => ({ ...f, smtp_host: e.target.value }))} />
            </div>
            <div>
              <label className="label">SMTP Port (587 TLS / 465 SSL)</label>
              <input className="input" type="number" placeholder="587"
                value={form.smtp_port} onChange={e => setForm(f => ({ ...f, smtp_port: e.target.value }))} />
            </div>
            <div>
              <label className="label">SMTP Username / Sender Email</label>
              <input className="input" placeholder="alerts@yourisp.com"
                value={form.smtp_user} onChange={e => setForm(f => ({ ...f, smtp_user: e.target.value }))} />
            </div>
            <div>
              <label className="label">SMTP Password / App Password {status.email && '(blank to keep)'}</label>
              <input className="input" type="password" placeholder="••••••••"
                value={form.smtp_password} onChange={e => setForm(f => ({ ...f, smtp_password: e.target.value }))} />
            </div>
            <div className="sm:col-span-2">
              <label className="label">Alert Recipient Emails (comma-separated)</label>
              <input className="input" placeholder="noc@yourisp.com, owner@yourisp.com"
                value={form.alert_emails} onChange={e => setForm(f => ({ ...f, alert_emails: e.target.value }))} />
            </div>
          </div>
        </div>

        {/* SMS */}
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
              <Phone size={14} className="text-sky-400" /> SMS Alerts (Africa&apos;s Talking / Twilio)
            </h2>
            <div className="flex items-center gap-2">
              <StatusPill active={status.sms} />
              <button type="button" onClick={() => sendTest('sms')} className="btn-secondary py-1 px-2.5 text-xs">Test</button>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="label">SMS Provider</label>
              <select className="input" value={form.sms_provider} onChange={e => setForm(f => ({ ...f, sms_provider: e.target.value }))}>
                <option value="">Disabled</option>
                <option value="africastalking">Africa&apos;s Talking</option>
                <option value="twilio">Twilio</option>
              </select>
            </div>
            <div>
              <label className="label">Username (AT) or Account SID (Twilio)</label>
              <input className="input" placeholder="sandbox or ACxxxx"
                value={form.sms_username} onChange={e => setForm(f => ({ ...f, sms_username: e.target.value }))} />
            </div>
            <div>
              <label className="label">API Key / Auth Token {status.sms && '(blank to keep)'}</label>
              <input className="input" type="password" placeholder="••••••••"
                value={form.sms_api_key} onChange={e => setForm(f => ({ ...f, sms_api_key: e.target.value }))} />
            </div>
            <div>
              <label className="label">Sender ID (optional AT) / From # (Twilio)</label>
              <input className="input" placeholder="YOURISP or +1..."
                value={form.sms_sender_id} onChange={e => setForm(f => ({ ...f, sms_sender_id: e.target.value }))} />
            </div>
            <div className="sm:col-span-2">
              <label className="label">Technician Phone Numbers (comma-separated, E.164 format)</label>
              <input className="input" placeholder="+254712345678, +254722000111"
                value={form.alert_phones} onChange={e => setForm(f => ({ ...f, alert_phones: e.target.value }))} />
            </div>
          </div>
        </div>

        {/* WhatsApp */}
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
              <MessageSquare size={14} className="text-green-400" /> WhatsApp Alerts (Meta Cloud / Twilio)
            </h2>
            <div className="flex items-center gap-2">
              <StatusPill active={status.whatsapp} />
              <button type="button" onClick={() => sendTest('whatsapp')} className="btn-secondary py-1 px-2.5 text-xs">Test</button>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="label">WhatsApp Provider</label>
              <select className="input" value={form.whatsapp_provider} onChange={e => setForm(f => ({ ...f, whatsapp_provider: e.target.value }))}>
                <option value="">Disabled</option>
                <option value="meta">Meta WhatsApp Cloud API</option>
                <option value="twilio">Twilio WhatsApp</option>
              </select>
            </div>
            <div>
              <label className="label">Phone Number ID (Meta) or From # (Twilio)</label>
              <input className="input" placeholder="1029384756 or +14155238886"
                value={form.whatsapp_phone_id} onChange={e => setForm(f => ({ ...f, whatsapp_phone_id: e.target.value }))} />
            </div>
            <div>
              <label className="label">Bearer Token (Meta) or SID:Token (Twilio) {status.whatsapp && '(blank to keep)'}</label>
              <input className="input" type="password" placeholder="••••••••"
                value={form.whatsapp_token} onChange={e => setForm(f => ({ ...f, whatsapp_token: e.target.value }))} />
            </div>
            <div>
              <label className="label">Recipient WhatsApp Numbers (comma-separated)</label>
              <input className="input" placeholder="+254712345678"
                value={form.whatsapp_to} onChange={e => setForm(f => ({ ...f, whatsapp_to: e.target.value }))} />
            </div>
          </div>
        </div>

        {/* Webhook */}
        <div className="card space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-300 flex items-center gap-2">
              <Webhook size={14} className="text-purple-400" /> Slack / Discord / n8n Webhook
            </h2>
            <div className="flex items-center gap-2">
              <StatusPill active={status.webhook} />
              <button type="button" onClick={() => sendTest('webhook')} className="btn-secondary py-1 px-2.5 text-xs">Test</button>
            </div>
          </div>
          <div>
            <label className="label">Webhook URL</label>
            <input className="input" placeholder="https://discord.com/api/webhooks/... or https://hooks.slack.com/..."
              value={form.webhook_url} onChange={e => setForm(f => ({ ...f, webhook_url: e.target.value }))} />
          </div>
        </div>

        <button type="submit" disabled={saving} className="btn-primary flex items-center gap-2">
          <Save size={15} /> {saving ? 'Saving…' : 'Save All Settings'}
        </button>
      </form>
    </div>
  )
}
