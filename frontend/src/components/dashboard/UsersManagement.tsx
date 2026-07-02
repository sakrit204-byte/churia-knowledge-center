'use client'

import { useEffect, useState } from 'react'
import { RefreshCw, Loader2, UserCog, ShieldCheck } from 'lucide-react'

import { api } from '../../lib/api'
import { fmtDate } from '../../lib/review'

interface ManagedUser {
  id: string
  email: string
  full_name: string
  role: string
  organization?: string | null
  is_active: boolean
  created_at?: string
  last_login_at?: string | null
}

// Roles a superadmin may assign from the UI (superadmin is DB-only).
const ASSIGNABLE = ['viewer', 'publisher', 'reviewer', 'operator']

const roleBadge: Record<string, string> = {
  superadmin: 'badge-bypass',
  operator: 'badge-review',
  reviewer: 'badge-published',
  publisher: 'badge-revision',
  viewer: 'badge-draft',
  public: 'badge-draft',
}

export default function UsersManagement() {
  const [users, setUsers] = useState<ManagedUser[]>([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ kind: string; text: string } | null>(null)
  const [pending, setPending] = useState<Record<string, string>>({})

  const load = async () => {
    try {
      setBusy(true)
      const res = await api.get('/admin/users', { params: { limit: 200 } })
      setUsers(res.data?.items ?? [])
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Could not load users.' })
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => { load() }, [])

  const assign = async (u: ManagedUser) => {
    const role = pending[u.id]
    if (!role || role === u.role) return
    try {
      setBusy(true)
      setMsg(null)
      await api.patch(`/auth/users/${u.id}/role`, {
        role,
        reason: 'Role assigned by administrator via dashboard',
      })
      setMsg({ kind: 'ok', text: `${u.full_name} is now ${role}.` })
      setPending((p) => ({ ...p, [u.id]: '' }))
      load()
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || e?.response?.data?.message || 'Could not update role.' })
    } finally {
      setBusy(false)
    }
  }

  const reviewerCount = users.filter((u) => u.role === 'reviewer' && u.is_active).length

  return (
    <div>
      {msg && <div className={`dash-note ${msg.kind}`}>{msg.text}</div>}

      <div className="dash-note">
        <ShieldCheck size={15} style={{ display: 'inline', marginRight: 6, verticalAlign: '-2px' }} />
        Assign reviewers, operators, or researchers here. <strong>{reviewerCount}/3</strong> reviewer slots used.
        Super-admin accounts can only be created directly in the database.
      </div>

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', margin: '16px 2px 14px' }}>
        <h2 style={{ fontSize: 16, fontWeight: 600 }}>All accounts ({users.length})</h2>
        <button className="btn btn-ghost" onClick={load} disabled={busy}><RefreshCw size={14} /> Refresh</button>
      </div>

      {busy && users.length === 0 ? (
        <div className="dash-state"><Loader2 /> Loading…</div>
      ) : (
        <div className="dash-grid">
          {users.map((u) => (
            <div key={u.id} className="dash-card">
              <div className="dash-card-head">
                <div>
                  <div className="dash-card-title">{u.full_name}</div>
                  <div className="dash-card-meta" style={{ marginTop: 6 }}>
                    <span>{u.email}</span>
                    {u.organization && <span>{u.organization}</span>}
                    <span>Joined {fmtDate(u.created_at)}</span>
                    {!u.is_active && <span className="badge badge-rejected">deactivated</span>}
                  </div>
                </div>
                <span className={`badge ${roleBadge[u.role] || 'badge-draft'}`}>{u.role}</span>
              </div>

              {u.role !== 'superadmin' && (
                <div className="dash-card-actions" style={{ alignItems: 'center' }}>
                  <UserCog size={16} color="#93a1b5" />
                  <select
                    value={pending[u.id] ?? u.role}
                    onChange={(e) => setPending((p) => ({ ...p, [u.id]: e.target.value }))}
                    style={{ background: 'rgba(0,0,0,0.3)', border: '1px solid rgba(255,255,255,0.12)', borderRadius: 8, padding: '8px 10px', color: '#fff', fontSize: 13 }}
                  >
                    {ASSIGNABLE.map((r) => <option key={r} value={r}>{r}</option>)}
                  </select>
                  <button
                    className="btn btn-primary"
                    onClick={() => assign(u)}
                    disabled={busy || !pending[u.id] || pending[u.id] === u.role}
                  >
                    Update role
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
