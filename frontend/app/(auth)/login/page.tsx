'use client'

import '../../../src/styles/login.css'

import { useState } from 'react'

import { useRouter } from 'next/navigation'

import { useAuth } from '../../../src/context/AuthContext'

export default function LoginPage() {

  const router = useRouter()
  const { signIn, signUp, signOut } = useAuth()

  const [mode, setMode] =
    useState<'public' | 'admin'>('public')

  const [fullName, setFullName] =
    useState('')

  const [email, setEmail] =
    useState('')

  const [password, setPassword] =
    useState('')

  const [loading, setLoading] =
    useState(false)

  const [error, setError] =
    useState('')

  // LOGIN
  const handleLogin = async () => {

    try {

      setLoading(true)

      setError('')

      const profile = await signIn(email, password)

      const role = profile.role || 'public'

      // ADMIN LOGIN
      if (mode === 'admin') {

        if (role !== 'superadmin' && role !== 'operator' && role !== 'reviewer') {

          await signOut()

          setError(
            'This account does not have admin access.'
          )

          return
        }

        router.push('/admin')

      } else {

        router.push('/knowledge')
      }

    } catch (err: any) {

      const msg = err.response?.data?.detail || err.message || 'Login failed.'
      setError(msg)

    } finally {

      setLoading(false)
    }
  }

  // SIGNUP
  const handleSignup = async () => {

    try {

      setLoading(true)

      setError('')

      await signUp(email, password, fullName)

      setError('Registration successful! Please check your email to verify your address, then login.')

    } catch (err: any) {

      const msg = err.response?.data?.detail || err.message || 'Signup failed.'
      setError(msg)

    } finally {

      setLoading(false)
    }
  }

  return (

    <main className="auth-page">

      <div className="auth-container">

        {/* LEFT SIDE */}
        <section className="auth-left">

          {/* BACKGROUND ELEMENTS */}
          <div className="auth-left-overlay" />

          <div className="auth-orb orb-1" />
          <div className="auth-orb orb-2" />
          <div className="auth-orb orb-3" />

          <div className="auth-grid-lines" />

          {/* CONTENT */}
          <div className="auth-badge">
            Government of Nepal
          </div>

          <h1 className="auth-title">
            Churia <span>Knowledge</span> Center
          </h1>

          <p className="auth-subtitle">
            National environmental knowledge repository
            for Chure research, watershed intelligence,
            biodiversity documentation, and climate
            resilience systems across Nepal.
          </p>

          <div className="auth-meta">

            <div className="auth-meta-item">
              Research Repository
            </div>

            <div className="auth-meta-item">
              Climate Intelligence
            </div>

            <div className="auth-meta-item">
              Watershed Systems
            </div>

          </div>

        </section>

        {/* RIGHT SIDE */}
        <section className="auth-right">

          <div className="login-card">

            <h2 className="login-title">
              Welcome
            </h2>

            <p className="login-subtitle">
              Access the Churia knowledge platform
            </p>

            {/* TOGGLE */}
            <div className="mode-toggle">

              <button
                onClick={() => setMode('public')}
                className={`mode-button ${
                  mode === 'public'
                    ? 'active'
                    : ''
                }`}
              >
                User
              </button>

              <button
                onClick={() => setMode('admin')}
                className={`mode-button ${
                  mode === 'admin'
                    ? 'active'
                    : ''
                }`}
              >
                Admin
              </button>

            </div>

            {/* FORM */}
            <div className="auth-form">

              {mode === 'public' && (

                <input
                  type="text"
                  placeholder="Full Name"
                  value={fullName}
                  onChange={(e) =>
                    setFullName(e.target.value)
                  }
                  className="auth-input"
                />

              )}

              <input
                type="email"
                placeholder="Email Address"
                value={email}
                onChange={(e) =>
                  setEmail(e.target.value)
                }
                className="auth-input"
              />

              <input
                type="password"
                placeholder="Password"
                value={password}
                onChange={(e) =>
                  setPassword(e.target.value)
                }
                className="auth-input"
              />

              {error && (

                <div className="auth-error">
                  {error}
                </div>

              )}

              <button
                onClick={handleLogin}
                disabled={loading}
                className="primary-button"
              >
                {loading
                  ? 'Please wait...'
                  : mode === 'admin'
                  ? 'Login as Admin'
                  : 'Login as User'}
              </button>

              {mode === 'public' && (

                <button
                  onClick={handleSignup}
                  disabled={loading}
                  className="secondary-button"
                >
                  Create User Account
                </button>

              )}

            </div>

          </div>

        </section>

      </div>

    </main>
  )
}