import { useEffect, useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router-dom';
import { Briefcase, LogIn, LogOut, Menu, X } from 'lucide-react';
import { useWorkspace } from '../../context/useWorkspace';
import { APP_NAV_ITEMS } from './navigation';

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const { user, isAuthenticated, counts, profileSummary, signOut } = useWorkspace();

  useEffect(() => {
    if (!mobileOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key === 'Escape') setMobileOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [mobileOpen]);

  const displayEmail = user?.email || profileSummary?.email || '';
  const displayName =
    profileSummary?.full_name || user?.user_metadata?.full_name || 'JobTrack Member';

  const badgeCounts = {
    '/saved': counts.saved,
    '/tracker': counts.applications,
  };

  return (
    <div className="min-h-screen bg-cream-50 text-espresso-900 flex flex-col lg:flex-row">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-espresso-800 focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:text-cream-50"
      >
        Skip to main content
      </a>

      {/* Desktop Sidebar */}
      <aside className="hidden lg:flex lg:w-64 lg:flex-col lg:fixed lg:inset-y-0 border-r border-cream-200 bg-cream-100/80">
        <div className="flex h-16 items-center gap-2.5 px-6 border-b border-cream-200">
          <Link to="/" className="flex items-center gap-2.5 rounded-lg">
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-espresso-800 text-cream-50">
              <Briefcase className="h-4 w-4" />
            </span>
            <div>
              <span className="block text-base font-semibold tracking-tight text-espresso-900">
                JobTrack
              </span>
              <span className="block text-[11px] text-espresso-500">AI Career Workspace</span>
            </div>
          </Link>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-5" aria-label="Workspace navigation">
          {APP_NAV_ITEMS.map(({ to, label, icon: Icon }) => {
            const count = badgeCounts[to];
            return (
              <NavLink
                key={to}
                to={to}
                className={({ isActive }) =>
                  `flex items-center justify-between gap-2 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-espresso-800 text-cream-50'
                      : 'text-espresso-700 hover:bg-cream-200/70 hover:text-espresso-900'
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    <span className="flex items-center gap-3">
                      <Icon className="h-4 w-4 shrink-0" />
                      <span>{label}</span>
                    </span>
                    {count > 0 && (
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold tabular-nums ${
                          isActive
                            ? 'bg-cream-50/20 text-cream-50'
                            : 'bg-cream-200 text-espresso-800'
                        }`}
                      >
                        {count}
                      </span>
                    )}
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-cream-200 p-4 space-y-2.5">
          {isAuthenticated && displayEmail && (
            <div className="rounded-lg border border-cream-200 bg-white/80 px-3 py-2">
              <p className="truncate text-xs font-semibold text-espresso-900">{displayName}</p>
              <p className="truncate text-[11px] text-espresso-500">{displayEmail}</p>
            </div>
          )}

          {isAuthenticated ? (
            <button
              type="button"
              onClick={signOut}
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-cream-300 bg-white px-3 py-2 text-sm font-medium text-espresso-800 transition-colors hover:bg-cream-100"
            >
              <LogOut className="h-4 w-4" />
              <span>Sign out</span>
            </button>
          ) : (
            <Link
              to="/auth?mode=login"
              className="flex w-full items-center justify-center gap-2 rounded-lg border border-cream-300 bg-white px-3 py-2 text-sm font-medium text-espresso-800 transition-colors hover:bg-cream-100"
            >
              <LogIn className="h-4 w-4" />
              <span>Sign in / Register</span>
            </Link>
          )}
        </div>
      </aside>

      {/* Mobile Header */}
      <header className="sticky top-0 z-30 flex h-14 items-center justify-between border-b border-cream-200 bg-cream-50/95 px-4 backdrop-blur lg:hidden">
        <Link to="/" className="flex items-center gap-2">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-espresso-800 text-cream-50">
            <Briefcase className="h-4 w-4" />
          </span>
          <span className="text-base font-semibold text-espresso-900">JobTrack</span>
        </Link>

        <button
          type="button"
          onClick={() => setMobileOpen((prev) => !prev)}
          aria-expanded={mobileOpen}
          aria-controls="mobile-nav-drawer"
          aria-label="Toggle navigation menu"
          className="rounded-lg border border-cream-200 bg-white p-2 text-espresso-800"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </header>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div
          id="mobile-nav-drawer"
          className="border-b border-cream-200 bg-cream-100 px-4 py-3 lg:hidden"
        >
          <nav className="space-y-1" aria-label="Mobile workspace navigation">
            {APP_NAV_ITEMS.map(({ to, label, icon: Icon }) => {
              const count = badgeCounts[to];
              return (
                <NavLink
                  key={to}
                  to={to}
                  onClick={() => setMobileOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center justify-between gap-3 rounded-lg px-3 py-2 text-sm font-medium ${
                      isActive
                        ? 'bg-espresso-800 text-cream-50'
                        : 'text-espresso-700 hover:bg-cream-200/70'
                    }`
                  }
                >
                  <span className="flex items-center gap-3">
                    <Icon className="h-4 w-4" />
                    <span>{label}</span>
                  </span>
                  {count > 0 && (
                    <span className="rounded-full bg-cream-200 px-2 py-0.5 text-[11px] font-semibold text-espresso-800">
                      {count}
                    </span>
                  )}
                </NavLink>
              );
            })}
            {isAuthenticated ? (
              <button
                type="button"
                onClick={() => {
                  signOut();
                  setMobileOpen(false);
                }}
                className="mt-2 flex w-full items-center gap-3 rounded-lg border border-cream-300 bg-white px-3 py-2 text-sm font-medium text-espresso-800"
              >
                <LogOut className="h-4 w-4" />
                <span>Sign out</span>
              </button>
            ) : (
              <Link
                to="/auth?mode=login"
                onClick={() => setMobileOpen(false)}
                className="mt-2 flex items-center gap-3 rounded-lg border border-cream-300 bg-white px-3 py-2 text-sm font-medium text-espresso-800"
              >
                <LogIn className="h-4 w-4" />
                <span>Sign in / Register</span>
              </Link>
            )}
          </nav>
        </div>
      )}

      {/* Main Content */}
      <div className="flex-1 lg:pl-64">
        <main id="main-content" className="mx-auto max-w-6xl px-4 py-6 sm:px-6 lg:px-10 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
