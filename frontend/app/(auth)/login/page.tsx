'use client'

import '../../../src/styles/login.css'

import { useState } from 'react'
import { useRouter } from 'next/navigation'

import { useAuth } from '../../../src/context/AuthContext'

// The backend returns 422 as { message, errors: [{field, message}] } and other
// errors as { detail } — surface the specific reason, not a generic message.
function extractError(err: any, fallback: string): string {
  const d = err?.response?.data
  if (d?.detail) return typeof d.detail === 'string' ? d.detail : fallback
  if (Array.isArray(d?.errors) && d.errors.length) {
    return d.errors.map((e: any) => e?.message || e?.msg || String(e)).join(' • ')
  }
  return d?.message || err?.message || fallback
}

function routeForRole(role: string): string {
  switch (role) {
    case 'superadmin':
    case 'operator':
      return '/dashboard/admin'
    case 'reviewer':
      return '/dashboard/reviewer'
    case 'publisher':
      return '/dashboard'
    default:
      return '/knowledge'
  }
}

export default function LoginPage() {
  const router = useRouter()
  const { signIn, signUp } = useAuth()

  const [mode, setMode] = useState<'signin' | 'signup'>('signin')
  const [accountType, setAccountType] = useState<'viewer' | 'researcher'>('viewer')

  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [organization, setOrganization] = useState('')
  const [institutionId, setInstitutionId] = useState('')

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [ok, setOk] = useState('')

  const handleLogin = async () => {
    try {
      setLoading(true); setError(''); setOk('')
      const profile = await signIn(email, password)
      router.push(routeForRole(profile.role || 'viewer'))
    } catch (err: any) {
      setError(extractError(err, 'Login failed.'))
    } finally {
      setLoading(false)
    }
  }

  const handleSignup = async () => {
    try {
      setLoading(true); setError(''); setOk('')
      await signUp(email, password, fullName, {
        accountType,
        organization: organization || null,
        institutionId: institutionId || null,
      })
      setError('')
      setOk(
        accountType === 'researcher'
          ? 'Researcher account created. You can now sign in with your institutional email.'
          : 'Reader account created. You can now sign in.'
      )
      setMode('signin')
    } catch (err: any) {
      setError(extractError(err, 'Sign up failed.'))
    } finally {
      setLoading(false)
    }
  }

  const isSignup = mode === 'signup'
  const isResearcher = accountType === 'researcher'

  return (
    <main className="auth-page">
      <div className="auth-container">
        <section className="auth-left">
          <div className="auth-left-overlay" />
          <div className="auth-orb orb-1" />
          <div className="auth-orb orb-2" />
          <div className="auth-orb orb-3" />
          <div className="auth-grid-lines" />
          <div className="auth-badge">Government of Nepal</div>
          <h1 className="auth-title">Churia <span>Knowledge</span> Center</h1>
          <p className="auth-subtitle">
            National environmental knowledge repository for Chure research,
            watershed intelligence, biodiversity documentation, and climate
            resilience systems across Nepal.
          </p>
          <div className="auth-meta">
            <div className="auth-meta-item">Research Repository</div>
            <div className="auth-meta-item">Climate Intelligence</div>
            <div className="auth-meta-item">Watershed Systems</div>
          </div>
        </section>

        <section className="auth-right">
          <div className="login-card">
            <h2 className="login-title">{isSignup ? 'Create account' : 'Welcome'}</h2>
            <p className="login-subtitle">
              {isSignup ? 'Join as a reader or a researcher' : 'Access the Churia knowledge platform'}
            </p>

            {/* Sign in / Create account toggle */}
            <div className="mode-toggle">
              <button onClick={() => setMode('signin')} className={`mode-button ${!isSignup ? 'active' : ''}`}>Sign In</button>
              <button onClick={() => setMode('signup')} className={`mode-button ${isSignup ? 'active' : ''}`}>Create Account</button>
            </div>

            <div className="auth-form">
              {/* account type — only on signup */}
              {isSignup && (
                <div className="mode-toggle" style={{ marginBottom: 4 }}>
                  <button onClick={() => setAccountType('viewer')} className={`mode-button ${!isResearcher ? 'active' : ''}`}>Reader</button>
                  <button onClick={() => setAccountType('researcher')} className={`mode-button ${isResearcher ? 'active' : ''}`}>Researcher</button>
                </div>
              )}

              {isSignup && (
                <input className="auth-input" type="text" placeholder="Full Name"
                  value={fullName} onChange={(e) => setFullName(e.target.value)} />
              )}

              <input className="auth-input" type="email"
                placeholder={isSignup && isResearcher ? 'Institutional Email Address' : 'Email Address'}
                value={email} onChange={(e) => setEmail(e.target.value)} />

              <input className="auth-input" type="password" placeholder="Password"
                value={password} onChange={(e) => setPassword(e.target.value)} />

              {isSignup && (
                <p className="login-subtitle" style={{ fontSize: 11.5, marginTop: -4 }}>
                  Password: min 12 characters with an uppercase letter, a lowercase letter, a number, and a symbol.
                </p>
              )}

              {/* researcher-only fields */}
              {isSignup && isResearcher && (
                <>
                  <input className="auth-input" type="text" placeholder="Institution / Organization"
                    value={organization} onChange={(e) => setOrganization(e.target.value)} />
                  <input className="auth-input" type="text" placeholder="Institutional / Researcher ID"
                    value={institutionId} onChange={(e) => setInstitutionId(e.target.value)} />
                  <p className="login-subtitle" style={{ fontSize: 12, marginTop: -4 }}>
                    Researchers must use an institutional email (personal providers like Gmail are not accepted)
                    and provide a valid institutional ID.
                  </p>
                </>
              )}

              {error && <div className="auth-error">{error}</div>}
              {ok && <div className="auth-error" style={{ background: 'rgba(16,185,129,0.12)', color: '#6ee7b7', borderColor: 'rgba(16,185,129,0.3)' }}>{ok}</div>}

              {isSignup ? (
                <button onClick={handleSignup} disabled={loading} className="primary-button">
                  {loading ? 'Please wait…' : isResearcher ? 'Create Researcher Account' : 'Create Reader Account'}
                </button>
              ) : (
                <button onClick={handleLogin} disabled={loading} className="primary-button">
                  {loading ? 'Please wait…' : 'Sign In'}
                </button>
              )}
            </div>

            <p className="login-subtitle" style={{ fontSize: 11.5, marginTop: 16, opacity: 0.7 }}>
              Reviewers and operators are assigned by an administrator. Administrator accounts are provisioned directly.
            </p>
          </div>
        </section>
      </div>
    </main>
  )
}
