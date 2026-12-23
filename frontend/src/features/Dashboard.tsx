import { LearningDashboard } from './LearningDashboard'
import { FinanceDashboard } from './Analytics'
import { ArrowRight, Building2, DoorOpen, Network, School, UsersRound } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api, type Summary } from '../api/client'
import { directoryKey } from '../app/session'
import { ErrorNote, Loading } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { useWorkspace } from '../layouts/AppLayout'

const metrics = [
  { key: 'schools', label: 'activeSchools', icon: School, to: '/schools' },
  { key: 'branches', label: 'activeBranches', icon: Network, to: '/branches' },
  { key: 'rooms', label: 'activeRooms', icon: DoorOpen, to: '/rooms' },
  { key: 'teachers', label: 'activeTeachers', icon: UsersRound, to: '/teachers' },
] as const

export function Dashboard() {
  const { t, locale } = useLanguage()
  const { account, workspace } = useWorkspace()
  const admin = account.role === 'ADMIN'
  const personal = workspace?.kind === 'PERSONAL'
  const query = useQuery({
    queryKey: [...directoryKey, 'summary', workspace?.id ?? account.id],
    queryFn: ({ signal }) => api<Summary>(workspace ? `/workspaces/${workspace.id}/summary` : '/schools/summary', { signal }),
    enabled: !!workspace || admin,
  })
  const stats = metrics.filter(item => typeof query.data?.[item.key] === 'number')
  const formatter = new Intl.NumberFormat(locale)
  return <div className="dashboard">
    <section className="hero">
      <div className="hero-accent" aria-hidden="true" />
      <div className="hero-content">
        <div className="hero-context"><Building2 size={15} aria-hidden="true" />
          {workspace ? personal ? t('personal') : workspace.name : t(admin ? 'allSchools' : 'workspace')}
        </div>
        <h1>{t('welcome', { name: account.first_name })}</h1>
        <p>{t(personal ? 'personalIntro' : admin ? 'adminIntro' : 'schoolIntro')}</p>
        {admin && <Link className="button button-primary hero-action" to="/schools">{t('manageSchools')}<ArrowRight size={17} /></Link>}
        {personal && <Link className="button button-primary hero-action" to="/rooms">{t('rooms')}<ArrowRight size={17} /></Link>}
      </div>
    </section>
    <FinanceDashboard key={workspace?.id ?? 'all'} />
    {workspace && <LearningDashboard key={workspace.id} space={workspace} />}
    {query.isLoading && <Loading />}
    <ErrorNote error={query.error} retry={() => void query.refetch()} />
    {!!stats.length && <section className="dashboard-stats" aria-labelledby="stats-heading">
      <h2 id="stats-heading">{t('workspaceOverview')}</h2>
      <div className="metrics-grid">
        {stats.map(({ label, key, icon: Icon, to }) => {
          const content = <>
            <span className="icon-tile"><Icon size={21} aria-hidden="true" /></span>
            <span className="metric-label">{t(label)}</span>
            <strong>{formatter.format(query.data?.[key] ?? 0)}</strong>
          </>
          return admin || personal
            ? <Link className="metric-card" to={to} key={key}>{content}<ArrowRight className="metric-arrow" size={18} aria-hidden="true" /></Link>
            : <div className="metric-card" key={key}>{content}</div>
        })}
      </div>
    </section>}
  </div>
}
