import { useState } from 'react'
import { NavLink, Outlet } from 'react-router-dom'

/** Inline compass-rose SVG — the one branded icon in Atlas */
function CompassRose() {
  return (
    <svg
      width="22"
      height="22"
      viewBox="0 0 24 24"
      fill="none"
      aria-hidden="true"
      className="shrink-0"
    >
      {/* Outer ring */}
      <circle cx="12" cy="12" r="10.5" stroke="currentColor" strokeWidth="1.2" />
      {/* N pointer */}
      <polygon points="12,2 10,11 14,11" fill="currentColor" opacity="0.9" />
      {/* S pointer */}
      <polygon points="12,22 10,13 14,13" fill="currentColor" opacity="0.4" />
      {/* E pointer */}
      <polygon points="22,12 13,10 13,14" fill="currentColor" opacity="0.4" />
      {/* W pointer */}
      <polygon points="2,12 11,10 11,14" fill="currentColor" opacity="0.4" />
      {/* Centre dot */}
      <circle cx="12" cy="12" r="1.5" fill="currentColor" />
    </svg>
  )
}

const NAV_ITEMS = [
  { to: '/', label: 'Analyses', end: true },
  { to: '/college', label: 'College view', end: false },
  { to: '/settings', label: 'Settings', end: false },
]

export function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <div className="flex flex-col min-h-screen bg-paper text-ink">
      {/* ── Top bar ─────────────────────────────────────────────────────── */}
      <header className="sticky top-0 z-40 bg-paper-raised border-b border-line">
        <div className="mx-auto max-w-6xl flex items-center justify-between px-4 sm:px-6 h-14">
          {/* Wordmark */}
          <NavLink
            to="/"
            className="flex items-center gap-2 text-water no-underline"
            aria-label="Atlas home"
          >
            <CompassRose />
            <span
              style={{ fontFamily: "'Newsreader', Georgia, serif", fontWeight: 500, fontSize: '1.25rem' }}
              className="text-ink"
            >
              Atlas
            </span>
          </NavLink>

          {/* Desktop nav */}
          <nav className="hidden sm:flex items-center gap-1" aria-label="Main navigation">
            {NAV_ITEMS.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  [
                    'px-3 py-1.5 text-sm font-medium transition-colors rounded-sm',
                    isActive
                      ? 'text-water border-b-2 border-water'
                      : 'text-ink-soft hover:text-ink',
                  ].join(' ')
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>

          {/* Mobile hamburger */}
          <button
            type="button"
            className="sm:hidden p-2 rounded text-ink-soft hover:text-ink"
            aria-label={mobileOpen ? 'Close navigation' : 'Open navigation'}
            onClick={() => setMobileOpen((v) => !v)}
          >
            {/* Simple two-line icon */}
            <svg width="20" height="20" viewBox="0 0 20 20" fill="currentColor" aria-hidden>
              {mobileOpen ? (
                <path
                  fillRule="evenodd"
                  clipRule="evenodd"
                  d="M4.293 4.293a1 1 0 011.414 0L10 8.586l4.293-4.293a1 1 0 111.414 1.414L11.414 10l4.293 4.293a1 1 0 01-1.414 1.414L10 11.414l-4.293 4.293a1 1 0 01-1.414-1.414L8.586 10 4.293 5.707a1 1 0 010-1.414z"
                />
              ) : (
                <>
                  <rect y="4" width="20" height="2" rx="1" />
                  <rect y="9" width="20" height="2" rx="1" />
                  <rect y="14" width="20" height="2" rx="1" />
                </>
              )}
            </svg>
          </button>
        </div>

        {/* Mobile dropdown */}
        {mobileOpen && (
          <nav
            className="sm:hidden border-t border-line bg-paper-raised px-4 pb-3 pt-2 space-y-1"
            aria-label="Mobile navigation"
          >
            {NAV_ITEMS.map(({ to, label, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  [
                    'block px-2 py-2 text-sm font-medium rounded',
                    isActive
                      ? 'text-water bg-shoal'
                      : 'text-ink-soft hover:text-ink hover:bg-shoal/50',
                  ].join(' ')
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>
        )}
      </header>

      {/* ── Page content ────────────────────────────────────────────────── */}
      <main className="flex-1 px-4 sm:px-6 py-8 mx-auto w-full max-w-6xl">
        <Outlet />
      </main>
    </div>
  )
}
