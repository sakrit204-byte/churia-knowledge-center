'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { useEffect, useState } from 'react'
import { Search, User, LayoutDashboard, LogOut, Menu, X } from 'lucide-react'

import { useAuth } from '../../context/AuthContext'
import '../../styles/navbar.css'

const NAV_ITEMS = [
  { label: 'Home', href: '/' },
  { label: 'Knowledge Base', href: '/knowledge' },
  { label: 'Events', href: '/events' },
  { label: 'Research', href: '/research' },
  { label: 'Gateway', href: '/gateway' },
]

export function Navbar() {
  const { user, loading, signOut } = useAuth()
  const pathname = usePathname()

  const [now, setNow] = useState<Date | null>(null)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)

  useEffect(() => {
    setNow(new Date())
    const t = setInterval(() => setNow(new Date()), 1000)
    return () => clearInterval(t)
  }, [])

  const dashboardRoute = () => {
    switch (user?.role) {
      case 'superadmin':
      case 'operator':
        return '/dashboard/admin'
      case 'reviewer':
        return '/dashboard/reviewer'
      default:
        return '/dashboard'
    }
  }
  const canDashboard = !!user && !['public', 'viewer'].includes(user.role)
  const isActive = (href: string) => (href === '/' ? pathname === '/' : pathname.startsWith(href))

  const handleLogout = async () => {
    try { await signOut(); setProfileOpen(false); window.location.href = '/login' }
    catch (e) { console.error('Logout failed:', e) }
  }

  return (
    <header className="govnav">
      {/* ── Top blue banner ── */}
      <div className="govnav-top">
        <div className="govnav-inner">
          <Link href="/" className="govnav-brand">
            <span className="govnav-emblem">🇳🇵</span>
            <span className="govnav-brand-text">
              <span className="l1">नेपाल सरकार</span>
              <span className="l2">वन तथा वातावरण मन्त्रालय</span>
              <span className="l3">चुरिया ज्ञान केन्द्र · Churia Knowledge Center</span>
              <span className="l4">Building a Resilient Churia Region · BRCRN</span>
            </span>
          </Link>

          <div className="govnav-notice">
            <span className="govnav-notice-label">महत्त्वपूर्ण सूचना</span>
            <span className="govnav-notice-sep" />
            <span className="govnav-notice-text">
              Chure Climate Research &amp; Knowledge Repository — Watershed · Climate · Biodiversity
            </span>
          </div>

          <div className="govnav-date">
            <span className="govnav-flag">🇳🇵</span>
            <div>
              <div className="govnav-date-l1">Government Research Portal</div>
              <div className="govnav-date-l2">
                {now ? now.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' }) : ''}
                {now ? ' · ' + now.toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' }) : ''}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* ── White nav bar ── */}
      <div className="govnav-main">
        <div className="govnav-inner">
          <nav className="govnav-links">
            {NAV_ITEMS.map((it) => (
              <Link key={it.href} href={it.href} className={`govnav-link ${isActive(it.href) ? 'active' : ''}`}>
                {it.label}
              </Link>
            ))}
          </nav>

          <div className="govnav-right">
            <div className="govnav-search">
              <Search size={16} color="#8a97ad" />
              <input placeholder="Search publications…" />
            </div>

            {canDashboard && (
              <Link href={dashboardRoute()} className="govnav-dash">
                <LayoutDashboard size={15} /> Dashboard
              </Link>
            )}

            <button className="govnav-lang">ENG</button>

            {loading ? (
              <div className="govnav-avatar"><User size={18} /></div>
            ) : user ? (
              <div className="govnav-profile">
                <button className="govnav-avatar" onClick={() => setProfileOpen((o) => !o)}>
                  <User size={18} />
                </button>
                {profileOpen && (
                  <div className="govnav-dropdown">
                    <div className="govnav-dd-head">
                      <div className="govnav-dd-email">{user.email}</div>
                      <span className="govnav-dd-role">{user.role}</span>
                    </div>
                    {canDashboard && (
                      <Link href={dashboardRoute()} className="govnav-dd-item" onClick={() => setProfileOpen(false)}>
                        <LayoutDashboard size={16} /> Dashboard
                      </Link>
                    )}
                    <button className="govnav-dd-item danger" onClick={handleLogout}>
                      <LogOut size={16} /> Logout
                    </button>
                  </div>
                )}
              </div>
            ) : (
              <Link href="/login" className="govnav-btn-login"><User size={15} /> Sign in</Link>
            )}

            <button className="govnav-burger" onClick={() => setMobileOpen((o) => !o)}>
              {mobileOpen ? <X size={20} /> : <Menu size={20} />}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile */}
      <div className={`govnav-mobile ${mobileOpen ? 'open' : ''}`}>
        {NAV_ITEMS.map((it) => (
          <Link key={it.href} href={it.href} className={`govnav-link ${isActive(it.href) ? 'active' : ''}`} onClick={() => setMobileOpen(false)}>
            {it.label}
          </Link>
        ))}
        {user ? (
          <>
            {canDashboard && <Link href={dashboardRoute()} className="govnav-dash" style={{ marginTop: 8 }} onClick={() => setMobileOpen(false)}><LayoutDashboard size={15} /> Dashboard</Link>}
            <button className="govnav-btn-login" style={{ marginTop: 8, background: 'var(--gov-red)' }} onClick={handleLogout}><LogOut size={15} /> Logout</button>
          </>
        ) : (
          <Link href="/login" className="govnav-btn-login" style={{ marginTop: 8 }} onClick={() => setMobileOpen(false)}><User size={15} /> Sign in</Link>
        )}
      </div>
    </header>
  )
}
