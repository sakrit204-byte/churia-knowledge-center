'use client'

import {
  createContext,
  useContext,
  useEffect,
  useState,
} from 'react'
import { api } from '../lib/api'

export type UserProfile = {
  id: string
  email: string
  full_name: string
  role: string
  organization: string | null
  is_active: boolean
  email_verified: boolean
}

type AuthContextType = {
  user: UserProfile | null
  loading: boolean
  role: string | null
  signIn: (email: string, password: string) => Promise<UserProfile>
  signUp: (
    email: string,
    password: string,
    fullName: string,
    opts?: { accountType?: string; organization?: string | null; institutionId?: string | null }
  ) => Promise<void>
  signOut: () => Promise<void>
}

const AuthContext = createContext<AuthContextType>({
  user: null,
  loading: true,
  role: null,
  signIn: async () => ({} as UserProfile),
  signUp: async () => {},
  signOut: async () => {},
})

// The access token lives in memory ONLY (module scope) — never localStorage — so
// an XSS cannot exfiltrate a durable credential. The refresh token is an
// httpOnly cookie the browser sends automatically to /auth/refresh; JS can't
// read it. On reload the in-memory access token is gone and we silently
// re-obtain one from the cookie.
let accessToken: string | null = null

function setAccessToken(token: string | null) {
  accessToken = token
  if (token) api.defaults.headers.common['Authorization'] = `Bearer ${token}`
  else delete api.defaults.headers.common['Authorization']
}

export function AuthProvider({
  children,
}: {
  children: React.ReactNode
}) {
  const [user, setUser] = useState<UserProfile | null>(null)
  const [loading, setLoading] = useState(true)
  const [role, setRole] = useState<string | null>(null)

  const fetchProfile = async (): Promise<UserProfile> => {
    const res = await api.get('/auth/me')
    return res.data
  }

  const signIn = async (email: string, password: string): Promise<UserProfile> => {
    const res = await api.post('/auth/login', { email, password })
    setAccessToken(res.data.access_token)
    const profile = await fetchProfile()
    setUser(profile)
    setRole(profile.role)
    return profile
  }

  const signUp = async (
    email: string,
    password: string,
    fullName: string,
    opts?: { accountType?: string; organization?: string | null; institutionId?: string | null }
  ) => {
    await api.post('/auth/register', {
      email,
      password,
      full_name: fullName,
      account_type: opts?.accountType || 'viewer',
      organization: opts?.organization || null,
      institution_id: opts?.institutionId || null,
    })
  }

  const signOut = async () => {
    try {
      await api.post('/auth/logout', {})
    } catch {
      /* clearing local state below is what matters */
    }
    setAccessToken(null)
    setUser(null)
    setRole(null)
  }

  useEffect(() => {
    const initializeAuth = async () => {
      try {
        // Restore the session from the refresh cookie (the in-memory access
        // token does not survive a reload).
        const res = await api.post('/auth/refresh', {})
        setAccessToken(res.data.access_token)
        const profile = await fetchProfile()
        setUser(profile)
        setRole(profile.role)
      } catch {
        setAccessToken(null)
      }
      setLoading(false)
    }

    initializeAuth()

    const interceptor = api.interceptors.response.use(
      (response) => response,
      async (error) => {
        const originalRequest = error.config
        const url: string = originalRequest?.url || ''
        // Never try to refresh the auth endpoints themselves (avoids loops).
        const isAuthCall = url.includes('/auth/refresh') || url.includes('/auth/login')
        if (error.response?.status === 401 && !originalRequest._retry && !isAuthCall) {
          originalRequest._retry = true
          try {
            const res = await api.post('/auth/refresh', {})
            setAccessToken(res.data.access_token)
            originalRequest.headers['Authorization'] = `Bearer ${res.data.access_token}`
            return api(originalRequest)
          } catch (refreshErr) {
            setAccessToken(null)
            setUser(null)
            setRole(null)
            if (typeof window !== 'undefined') window.location.href = '/login'
          }
        }
        return Promise.reject(error)
      }
    )

    return () => {
      api.interceptors.response.eject(interceptor)
    }
  }, [])

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        role,
        signIn,
        signUp,
        signOut,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}
