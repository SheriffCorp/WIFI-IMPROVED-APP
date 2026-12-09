import { useEffect, useState } from 'react'
import { authApi } from '../services/api'
import { useAuthStore } from '../store/authStore'
import { Users as UsersIcon, Plus, Trash2, Shield, X } from 'lucide-react'

const ROLES = ['ADMIN', 'TECHNICIAN', 'VIEWER']
const EMPTY = { username: '', full_name: '', password: '', role: 'TECHNICIAN' }

export default function Users() {
  const { user: me } = useAuthStore()
  const [users, setUsers] = useState([])
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState(EMPTY)
  const [error, setError] = useState(null)

  const load = async () => {
    try {
      setUsers(await authApi.listUsers())
    } catch {}
  }

  useEffect(() => { load() }, [])

  const submit = async (e) => {
    e.preventDefault()
    setError(null)
    try {
      await authApi.createUser(form)
      setShowForm(false)
      setForm(EMPTY)
      load()
    } catch (err) {
      setError(err.response?.data?.detail || err.message)
    }
  }

  const changeRole = async (u, role) => {
    await authApi.updateUser(u.id, { role })
    load()
  }

  const toggleActive = async (u) => {
    await authApi.updateUser(u.id, { is_active: !u.is_active })
    load()
  }

  const remove = async (u) => {
    if (!confirm(`Delete user "${u.username}"?`)) return
    await authApi.deleteUser(u.id)
    load()
  }

  if (me?.role !== 'ADMIN' && me?.role !== 'SUPER_ADMIN') {
    return (
      <div className="p-6 text-slate-400">
        Admin access required to manage users.
      </div>
    )
  }

  return (
    <div className="p-4 md:p-6 space-y-6">
      <div className="flex items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold flex items-center gap-2">
            <UsersIcon size={20} className="text-sky-400" /> Users &amp; Permissions
          </h1>
          <p className="text-sm text-slate-400">Manage Admin, Technician, and Viewer accounts</p>
        </div>
        <button className="btn-primary flex items-center gap-2" onClick={() => { setError(null); setShowForm(true) }}>
          <Plus size={15} /> Add User
        </button>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-800">
        <table className="w-full text-sm">
          <thead className="bg-slate-900 text-slate-400 text-xs uppercase">
            <tr>
              <th className="px-4 py-3 text-left">Username</th>
              <th className="px-4 py-3 text-left">Full Name</th>
              <th className="px-4 py-3 text-left">Role</th>
              <th className="px-4 py-3 text-left">Status</th>
              <th className="px-4 py-3 text-left">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {users.map(u => (
              <tr key={u.id} className="hover:bg-slate-800/40">
                <td className="px-4 py-3 font-mono text-sky-400">{u.username}</td>
                <td className="px-4 py-3">{u.full_name || '—'}</td>
                <td className="px-4 py-3">
                  <select
                    className="input py-1 text-xs w-32"
                    value={u.role}
                    disabled={u.id === me.id}
                    onChange={(e) => changeRole(u, e.target.value)}
                  >
                    {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
                  </select>
                </td>
                <td className="px-4 py-3">
                  <button
                    disabled={u.id === me.id}
                    onClick={() => toggleActive(u)}
                    className={`px-2 py-0.5 rounded text-xs font-medium ${u.is_active ? 'bg-green-900/50 text-green-300' : 'bg-slate-800 text-slate-400'}`}
                  >
                    {u.is_active ? 'Active' : 'Disabled'}
                  </button>
                </td>
                <td className="px-4 py-3">
                  {u.id !== me.id && (
                    <button onClick={() => remove(u)} className="text-slate-400 hover:text-red-400">
                      <Trash2 size={14} />
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showForm && (
        <div className="fixed inset-0 z-50 bg-black/70 flex items-center justify-center p-4"
          onClick={e => { if (e.target === e.currentTarget) setShowForm(false) }}>
          <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-md p-6">
            <div className="flex items-center justify-between mb-4">
              <h2 className="font-bold text-lg flex items-center gap-2"><Shield size={18} /> Add User</h2>
              <button onClick={() => setShowForm(false)}><X size={18} className="text-slate-400" /></button>
            </div>
            {error && <div className="mb-3 text-xs text-red-400 bg-red-950/40 border border-red-800 rounded-lg p-2.5">{error}</div>}
            <form onSubmit={submit} className="space-y-4">
              <div>
                <label className="label">Username *</label>
                <input className="input" required value={form.username} onChange={e => setForm(f => ({ ...f, username: e.target.value }))} />
              </div>
              <div>
                <label className="label">Full Name</label>
                <input className="input" value={form.full_name} onChange={e => setForm(f => ({ ...f, full_name: e.target.value }))} />
              </div>
              <div>
                <label className="label">Password *</label>
                <input className="input" type="password" required value={form.password} onChange={e => setForm(f => ({ ...f, password: e.target.value }))} />
              </div>
              <div>
                <label className="label">Role</label>
                <select className="input" value={form.role} onChange={e => setForm(f => ({ ...f, role: e.target.value }))}>
                  {ROLES.map(r => <option key={r} value={r}>{r}</option>)}
                </select>
              </div>
              <div className="flex gap-3 justify-end pt-2">
                <button type="button" className="btn-secondary" onClick={() => setShowForm(false)}>Cancel</button>
                <button type="submit" className="btn-primary">Create User</button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  )
}
