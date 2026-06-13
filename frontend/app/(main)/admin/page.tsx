'use client'

import ProtectedRoute from '../../../src/components/auth/ProtectedRoute'

export default function AdminPage() {
  return (
    <ProtectedRoute adminOnly>
      <main className="min-h-screen bg-black text-white p-10">
        <h1 className="text-5xl font-bold mb-6">
          Admin Dashboard
        </h1>

        <p>
          Admin-only dashboard.
        </p>
      </main>
    </ProtectedRoute>
  )
}