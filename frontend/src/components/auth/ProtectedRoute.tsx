
'use client'

import { useEffect } from 'react'

import { useRouter } from 'next/navigation'

import { useAuth } from '../../context/AuthContext'

export default function ProtectedRoute({
  children,
  adminOnly = false,
}: {
  children: React.ReactNode
  adminOnly?: boolean
}) {

  const {
    user,
    loading,
    role,
  } = useAuth()

  const router = useRouter()

  useEffect(() => {

    if (loading) return

    if (!user) {
      router.push('/login')
      return
    }

    if (adminOnly && role !== 'admin') {
      router.push('/')
    }

  }, [
    user,
    loading,
    role,
    adminOnly,
    router,
  ])

  if (loading) {
    return (
      <div className="min-h-screen bg-black text-white flex items-center justify-center">
        Loading...
      </div>
    )
  }

  if (!user) return null

  if (adminOnly && role !== 'admin') {
    return null
  }

  return <>{children}</>
}