'use client'

import Link from 'next/link'

import {
  useEffect,
  useState,
} from 'react'

import {
  ChevronDown,
  Menu,
  Search,
  X,
  User,
  LayoutDashboard,
  LogOut,
} from 'lucide-react'

import {
  supabase,
} from '../../lib/supabase'

import '../../styles/navbar.css'

const NAV_ITEMS = [

  {
    label: 'Knowledge Base',
    href: '/knowledge',
  },

  {
    label: 'Research',
    href: '/research',
  },

  {
    label: 'Publications',
    href: '/publications',
  },

  {
    label: 'About',
    href: '/about',
  },

  {
    label: 'Contact',
    href: '/contact',
  },
]

interface UserData {

  email?: string

  role?: string

  avatar_url?: string
}

export function Navbar() {

  // ─────────────────────────────────────
  // STATES
  // ─────────────────────────────────────

  const [mobileOpen, setMobileOpen] =
    useState(false)

  const [profileOpen, setProfileOpen] =
    useState(false)

  // undefined = loading
  // null = guest
  // object = logged in
  const [user, setUser] =
    useState<
      UserData |
      null |
      undefined
    >(undefined)

  // ─────────────────────────────────────
  // SESSION SYNC
  // ─────────────────────────────────────

  useEffect(() => {

    getSession()

    const {
      data: listener,
    } = supabase.auth.onAuthStateChange(

      async (
        event,
        session
      ) => {

        // SIGNED OUT
        if (
          event ===
          'SIGNED_OUT'
        ) {

          setUser(null)

          return
        }

        // SIGNED IN / REFRESH
        if (session) {

          const role =

            session.user.app_metadata
              ?.user_role ||

            'public'

          setUser({

            email:
              session.user.email,

            role,

            avatar_url:
              session.user.user_metadata
                ?.avatar_url || '',
          })

          return
        }

        // FALLBACK
        await getSession()
      }
    )

    return () => {

      listener.subscription.unsubscribe()
    }

  }, [])

  // ─────────────────────────────────────
  // GET SESSION
  // ─────────────────────────────────────

  const getSession = async () => {

    try {

      const {
        data,
        error,
      } = await supabase.auth.getSession()

      if (error) {

        console.error(error)

        setUser(null)

        return
      }

      const session =
        data.session

      // NOT LOGGED IN
      if (!session?.user) {

        setUser(null)

        return
      }

      // JWT ROLE
      const role =

        session.user.app_metadata
          ?.user_role ||

        'public'

      setUser({

        email:
          session.user.email,

        role,

        avatar_url:
          session.user.user_metadata
            ?.avatar_url || '',
      })

    } catch (error) {

      console.error(
        'Session fetch failed:',
        error
      )

      setUser(null)
    }
  }

  // ─────────────────────────────────────
  // LOGOUT
  // ─────────────────────────────────────

  const handleLogout = async () => {

    try {

      await supabase.auth.signOut({

        scope: 'global',
      })

      setUser(null)

      setProfileOpen(false)

      window.location.href =
        '/login'

    } catch (error) {

      console.error(
        'Logout failed:',
        error
      )
    }
  }

  // ─────────────────────────────────────
  // DASHBOARD ROUTING
  // ─────────────────────────────────────

  const getDashboardRoute = () => {

    if (!user) {

      return '/login'
    }

    switch (user.role) {

      case 'superadmin':

        return '/dashboard/admin'

      case 'reviewer':

        return '/dashboard/reviewer'

      case 'operator':

        return '/dashboard/operator'

      case 'publisher':

        return '/dashboard/publisher'

      default:

        return '/dashboard'
    }
  }

  // ─────────────────────────────────────
  // UI
  // ─────────────────────────────────────

  return (

    <>

      {/* ───────────────── NAVBAR ───────────────── */}

      <header className="gov-navbar">

        {/* ───────────────── TOPBAR ───────────────── */}

        <div className="gov-topbar">

          <div className="container-custom gov-topbar-inner">

            {/* LEFT */}

            <div className="gov-brand">

              <div className="gov-emblem">

                <span className="text-3xl">
                  🇳🇵
                </span>

              </div>

              <div>

                <p className="gov-overline">
                  नेपाल सरकार
                </p>

                <h1 className="gov-title">
                  Churia Knowledge Center
                </h1>

                <p className="gov-subtitle">
                  Ministry of Forests and Environment
                </p>

              </div>

            </div>

            {/* CENTER */}

            <div className="gov-center-info">

              <p className="gov-center-label">
                Important Notice
              </p>

              <div className="gov-center-divider" />

              <p className="gov-center-text">

                Churia Climate Research &
                Knowledge Repository

              </p>

            </div>

            {/* RIGHT */}

            <div className="gov-right-panel">

              <p className="gov-right-top">
                Government Research Portal
              </p>

              <p className="gov-right-title">
                Nepal · BRCRN
              </p>

              <p className="gov-right-bottom">
                Watershed • Climate • Biodiversity
              </p>

            </div>

          </div>

        </div>

        {/* ───────────────── MAIN NAV ───────────────── */}

        <div className="gov-mainnav">

          <div className="container-custom gov-mainnav-inner">

            {/* LEFT NAV */}

            <nav className="gov-navlinks hidden lg:flex">

              {NAV_ITEMS.map((item) => (

                <Link
                  key={item.label}
                  href={item.href}
                  className="gov-navlink"
                >

                  <span>
                    {item.label}
                  </span>

                  <ChevronDown size={15} />

                </Link>

              ))}

            </nav>

            {/* RIGHT SIDE */}

            <div className="gov-nav-right">

              {/* SEARCH */}

              <div className="hidden lg:flex items-center">

                <div className="gov-search">

                  <Search
                    size={18}
                    className="text-slate-400 shrink-0"
                  />

                  <input
                    type="text"
                    placeholder="Search climate papers, GIS, biodiversity, river systems..."
                  />

                </div>

              </div>

              {/* PROFILE */}

              <div
                className="gov-profile-wrapper hidden lg:flex"
                onMouseEnter={() =>
                  setProfileOpen(true)
                }
                onMouseLeave={() =>
                  setProfileOpen(false)
                }
              >

                <button
                  type="button"
                  className="gov-profile-btn"
                >

                  {user?.avatar_url ? (

                    <img
                      src={user.avatar_url}
                      alt="Profile"
                      className="gov-profile-avatar"
                    />

                  ) : (

                    <User size={18} />

                  )}

                </button>

                {profileOpen && (

                  <div className="gov-profile-dropdown">

                    {/* LOADING */}

                    {user === undefined ? (

                      <div className="gov-profile-info">

                        <p className="gov-profile-email">
                          Loading...
                        </p>

                      </div>

                    ) : user ? (

                      <>
                        {/* USER INFO */}

                        <div className="gov-profile-info">

                          <p className="gov-profile-email">

                            {user.email}

                          </p>

                          <p className="gov-profile-role">

                            {user.role}

                          </p>

                        </div>

                        {/* DASHBOARD */}

                        <Link
                          href={
                            getDashboardRoute()
                          }
                          className="gov-profile-item"
                        >

                          <LayoutDashboard size={16} />

                          <span>
                            Dashboard
                          </span>

                        </Link>

                        {/* LOGOUT */}

                        <button
                          type="button"
                          onClick={handleLogout}
                          className="gov-profile-item logout"
                        >

                          <LogOut size={16} />

                          <span>
                            Logout
                          </span>

                        </button>

                      </>

                    ) : (

                      <>
                        {/* GUEST */}

                        <div className="gov-profile-info">

                          <p className="gov-profile-email">

                            Welcome Guest

                          </p>

                          <p className="gov-profile-role">

                            Login required for
                            uploads, dashboards,
                            bookmarking and publishing

                          </p>

                        </div>

                        {/* LOGIN */}

                        <Link
                          href="/login"
                          className="gov-profile-item"
                        >

                          <User size={16} />

                          <span>
                            Login

                          </span>

                        </Link>

                      </>

                    )}

                  </div>

                )}

              </div>

              {/* MOBILE MENU BUTTON */}

              <button
                type="button"
                onClick={() =>
                  setMobileOpen(!mobileOpen)
                }
                className="gov-mobile-toggle lg:hidden"
              >

                {mobileOpen ? (

                  <X size={24} />

                ) : (

                  <Menu size={24} />

                )}

              </button>

            </div>

          </div>

        </div>

      </header>

      {/* ───────────────── MOBILE MENU ───────────────── */}

      {mobileOpen && (

        <div className="gov-mobile-menu lg:hidden">

          <div className="container-custom gov-mobile-menu-inner">

            <div className="space-y-2">

              {/* NAV LINKS */}

              {NAV_ITEMS.map((item) => (

                <Link
                  key={item.label}
                  href={item.href}
                  className="gov-mobile-link"
                  onClick={() =>
                    setMobileOpen(false)
                  }
                >

                  <span>
                    {item.label}
                  </span>

                  <ChevronDown size={18} />

                </Link>

              ))}

              {/* AUTH SECTION */}

              <div className="pt-4 border-t border-white/10 mt-4">

                {user ? (

                  <>
                    {/* DASHBOARD */}

                    <Link
                      href={
                        getDashboardRoute()
                      }
                      className="gov-mobile-link"
                    >

                      <LayoutDashboard size={18} />

                      Dashboard

                    </Link>

                    {/* LOGOUT */}

                    <button
                      onClick={handleLogout}
                      className="gov-mobile-link w-full text-left"
                    >

                      <LogOut size={18} />

                      Logout

                    </button>

                  </>

                ) : (

                  <Link
                    href="/login"
                    className="gov-mobile-link"
                  >

                    <User size={18} />

                    Login

                  </Link>

                )}

              </div>

            </div>

          </div>

        </div>

      )}

    </>
  )
}