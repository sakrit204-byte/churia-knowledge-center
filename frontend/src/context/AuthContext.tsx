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
  signUp: (email: string, password: string, fullName: string, organization?: string) => Promise<void>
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

export function AuthProvider({
  children,
}: {
  children: React.ReactNode
}) {
  const [user, setUser] = useState<UserProfile | null>(null)
  const [loading, setLoading] = useState(true)
  const [role, setRole] = useState<string | null>(null)

  const saveTokens = (access: string, refresh: string) => {
    localStorage.setItem('ckc_access_token', access)
    localStorage.setItem('ckc_refresh_token', refresh)
    api.defaults.headers.common['Authorization'] = `Bearer ${access}`
  }

  const clearTokens = () => {
    localStorage.removeItem('ckc_access_token')
    localStorage.removeItem('ckc_refresh_token')
    delete api.defaults.headers.common['Authorization']
  }

  const fetchProfile = async (): Promise<UserProfile> => {
    const res = await api.get('/auth/me')
    return res.data
  }

  const signIn = async (email: string, password: string): Promise<UserProfile> => {
    const res = await api.post('/auth/login', { email, password })
    const { access_token, refresh_token } = res.data
    saveTokens(access_token, refresh_token)
    
    const profile = await fetchProfile()
    setUser(profile)
    setRole(profile.role)
    return profile
  }

  const signUp = async (
    email: string,
    password: string,
    fullName: string,
    organization?: string
  ) => {
    await api.post('/auth/register', {
      email,
      password,
      full_name: fullName,
      organization: organization || null,
    })
  }

  const signOut = async () => {
    clearTokens()
    setUser(null)
    setRole(null)
  }

  useEffect(() => {
    const initializeAuth = async () => {
      const access = localStorage.getItem('ckc_access_token')
      const refresh = localStorage.getItem('ckc_refresh_token')

      if (access) {
        api.defaults.headers.common['Authorization'] = `Bearer ${access}`
        try {
          const profile = await fetchProfile()
          setUser(profile)
          setRole(profile.role)
        } catch (err) {
          if (refresh) {
            try {
              const res = await api.post('/auth/refresh', { refresh_token: refresh })
              const { access_token, refresh_token } = res.data
              saveTokens(access_token, refresh_token)
              
              const profile = await fetchProfile()
              setUser(profile)
              setRole(profile.role)
            } catch (refreshErr) {
              clearTokens()
            }
          } else {
            clearTokens()
          }
        }
      }
      setLoading(false)
    }

    initializeAuth()

    const interceptor = api.interceptors.response.use(
      (response) => response,
      async (error) => {
        const originalRequest = error.config
        if (error.response?.status === 401 && !originalRequest._retry) {
          originalRequest._retry = true
          const refresh = localStorage.getItem('ckc_refresh_token')
          if (refresh) {
            try {
              const res = await api.post('/auth/refresh', { refresh_token: refresh })
              const { access_token, refresh_token } = res.data
              saveTokens(access_token, refresh_token)
              originalRequest.headers['Authorization'] = `Bearer ${access_token}`
              return api(originalRequest)
            } catch (refreshErr) {
              clearTokens()
              setUser(null)
              setRole(null)
              window.location.href = '/login'
            }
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