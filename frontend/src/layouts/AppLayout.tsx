
import { useEffect, useState } from 'react'
import { BarChart3, Building2, CalendarDays, ChevronDown, DoorOpen, GraduationCap, LayoutGrid, LogOut, Menu, Network, School, UserRound, UserRoundCheck, UsersRound, Wallet, X } from 'lucide-react'
import { NavLink, Outlet, useLocation, useOutletContext } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { api, type Account, type Locale, type WorkspaceOption } from '../api/client'
import { accountKey, queryClient, setAccount, workspaceKey } from '../app/session'
import { Brand, Button, ErrorNote, Loading } from '../components/ui'
import { LanguageSelect, useLanguage } from '../i18n/Language'
import type { Message } from '../i18n/messages'

export interface WorkspaceContext {
  account: Account
  workspace: WorkspaceOption | undefined
  spaces: WorkspaceOption[]
  selectWorkspace: (id: string) => void
  endAfterPasswordChange: () => void
}

export function useWorkspace() {
  return useOutletContext<WorkspaceContext>()
}

export function AppLayout({ account, endAfterPasswordChange }: {
  account: Account; endAfterPasswordChange: () => void
}) {
  const { t, change } = useLanguage()
  const location = useLocation()
  const admin = account.role === 'ADMIN'
  const storageKey = 'sova-workspace-' + account.id
  const [selection, setSelection] = useState(() => localStorage.getItem(storageKey) ?? '')
  const [menuOpen, setMenuOpen] = useState(false)
  const spacesQuery = useQuery({
    queryKey: [...workspaceKey, account.id],
    queryFn: ({ signal }) => api<WorkspaceOption[]>('/workspaces', { signal }),
  })
  const spaces = spacesQuery.data ?? []
  const workspace = spaces.find(space => space.id === selection) ?? (admin ? undefined : spaces[0])
  const selectWorkspace = (id: string) => {
    localStorage.setItem(storageKey, id)
    setSelection(id)
  }

  useEffect(() => { change(account.locale) }, [account.locale, change])

  const localeMutation = useMutation({
    mutationFn: (locale: Locale) => api<Account>('/me/locale', { method: 'PATCH', body: { locale } }),
    onMutate: locale => change(locale),
    onSuccess: updated => queryClient.setQueryData(accountKey, updated),
    onError: () => change(account.locale),
  })
  const logout = useMutation({
    mutationFn: () => api('/auth/logout', { method: 'POST' }),
    onSuccess: () => setAccount(null),
  })
  const entries = [
    { label: 'overview', icon: LayoutGrid, path: '/', visible: true, section: false },
    { label: 'calendar', icon: CalendarDays, path: '/calendar', visible: true, section: false },
    { label: 'students', icon: UserRoundCheck, path: '/students', visible: true, section: false },
    { label: 'groupsFormats', icon: GraduationCap, path: '/groups', visible: true, section: false },
    { label: 'payments', icon: Wallet, path: '/payments', visible: true, section: false },
    { label: 'analytics', icon: BarChart3, path: '/analytics', visible: true, section: false },
    { label: 'schools', icon: School, path: '/schools', visible: admin, section: true },
    { label: 'branches', icon: Network, path: '/branches', visible: admin, section: true },
    { label: 'rooms', icon: DoorOpen, path: '/rooms', visible: admin || workspace?.kind === 'PERSONAL', section: true },
    { label: 'teachers', icon: UsersRound, path: '/teachers', visible: admin, section: true },
  ] as const
  const pageLabel: Message = location.pathname === '/profile'
    ? 'profile' : entries.find(item => item.path === location.pathname)?.label ?? 'overview'
  const initials = (account.first_name.slice(0, 1) + account.last_name.slice(0, 1)).toLocaleUpperCase()
  const context = { account, workspace, selectWorkspace, spaces, endAfterPasswordChange }

  return <div className="app-shell">
    <a href="#main-content" className="skip-link">{t('skip')}</a>
    <aside className="sidebar">
      <NavLink className="sidebar-brand" to="/" aria-label="Sova HUB"><Brand /></NavLink>
      <Button className="mobile-menu icon-button" variant="ghost" onClick={() => setMenuOpen(!menuOpen)}
        aria-label={t('menu')} aria-controls="main-navigation" aria-expanded={menuOpen}>
        {menuOpen ? <X size={22} /> : <Menu size={22} />}
      </Button>
      <nav id="main-navigation" className={`sidebar-nav ${menuOpen ? 'menu-open' : ''}`} aria-label={t('navigation')}>
        {entries.filter(item => item.visible).map(({ path, label, icon: Icon, section }) => (
          <NavLink className={`nav-item ${section ? 'nav-section' : ''}`} to={path} end key={path} onClick={() => setMenuOpen(false)}>
            <Icon size={19} aria-hidden="true" />{t(label)}
          </NavLink>
        ))}
        <NavLink className="nav-item mobile-profile" to="/profile" onClick={() => setMenuOpen(false)}>
          <UserRound size={19} aria-hidden="true" />{t('profile')}
        </NavLink>
        <Button className="mobile-profile nav-logout" variant="ghost" disabled={logout.isPending} onClick={() => logout.mutate()}>
          <LogOut size={18} aria-hidden="true" />{t('logout')}
        </Button>
      </nav>
      <div className="sidebar-foot">
        <NavLink to="/profile" className="account-link">
          <span className="avatar" aria-hidden="true">{initials}</span>
          <span><b>{account.first_name} {account.last_name}</b><small>{t(admin ? 'adminRole' : 'teacherRole')}</small></span>
        </NavLink>
        <Button className="icon-button" variant="ghost" aria-label={t('logout')} title={t('logout')}
          disabled={logout.isPending} onClick={() => logout.mutate()}><LogOut size={18} /></Button>
      </div>
    </aside>
    <div className="app-body">
      <header className="topbar">
        <span className="breadcrumb"><LayoutGrid size={16} aria-hidden="true" /><span>{t(pageLabel)}</span></span>
        <label className="workspace-select">
          <Building2 size={17} aria-hidden="true" />
          <select aria-label={t('switcherLabel')} value={workspace?.id ?? ''} disabled={spacesQuery.isPending}
            onChange={event => selectWorkspace(event.target.value)}>
            {admin && <option value="">{t('allSchools')}</option>}
            {!admin && !spaces.length && <option value="">{t('workspace')}</option>}
            {spaces.map(space => <option key={space.id} value={space.id}>{space.kind === 'PERSONAL' ? t('personal') : space.name}</option>)}
          </select>
          <ChevronDown size={15} aria-hidden="true" />
        </label>
        <LanguageSelect onSelect={locale => { if (!localeMutation.isPending) localeMutation.mutate(locale) }} />
        <NavLink to="/profile" className="avatar topbar-profile" aria-label={t('profile')} title={t('profile')}>{initials}</NavLink>
      </header>
      <main className="main-content" id="main-content" tabIndex={-1}>
        <ErrorNote error={logout.error ?? localeMutation.error} />
        {spacesQuery.isPending ? <Loading /> : spacesQuery.isError
          ? <ErrorNote error={spacesQuery.error} retry={() => void spacesQuery.refetch()} />
          : <Outlet context={context} />}
      </main>
    </div>
  </div>
}
