import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Activity, ArrowRight, CalendarDays, GraduationCap, Plus, UsersRound } from 'lucide-react'
import { api, type WorkspaceOption } from '../api/client'
import type { EventSummary, LearningSummary } from '../api/learning'
import { Empty } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { EventInfo, learningKey, learningPath, localDay, QueryState } from './LearningShared'

export function LearningDashboard({ space }: { space: WorkspaceOption }) {
  const { t } = useLanguage()
  const summary = useQuery({
    queryKey: [...learningKey(space), 'summary'],
    queryFn: ({ signal }) => api<LearningSummary>(learningPath(space) + '/learning-summary', { signal }),
  })
  return <QueryState pending={summary.isPending} error={summary.error} retry={() => void summary.refetch()}>
    {summary.data && <LearningSummaryView summary={summary.data} space={space} />}
    <div className="form-actions dashboard-actions">
      <Link className="button button-primary" to="/students?student=new"><Plus size={17} />{t('addStudent')}</Link>
      <Link className="button button-secondary" to={'/calendar?new=1&day=' + localDay(new Date(), space.timezone)}><Plus size={17} />{t('addLesson')}</Link>
      <Link className="button button-ghost" to="/calendar">{t('calendar')}<ArrowRight size={17} /></Link>
    </div>
  </QueryState>
}

function LearningSummaryView({ summary, space }: { summary: LearningSummary; space: WorkspaceOption }) {
  const { t, locale } = useLanguage()
  const count = new Intl.NumberFormat(locale)
  const eventLink = (event: EventSummary) => <Link key={event.id} className="dashboard-event"
    to={'/calendar?lesson=' + event.id + '&day=' + localDay(event.starts_at, space.timezone)}>
    <EventInfo event={event} zone={space.timezone} />
  </Link>
  return <section className="dashboard-stats" aria-labelledby="learning-overview">
    <h2 id="learning-overview">{t('learningOverview')}</h2>
    <div className="metrics-grid">
      {([
        ['activeStudents', count.format(summary.active_students), UsersRound, '/students'],
        ['activeUnits', count.format(summary.active_units), GraduationCap, '/groups'],
        ['plannedToday', count.format(summary.planned_today), CalendarDays, '/calendar'],
        ['attendanceMonth', summary.attendance === null ? t('noData')
          : new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 }).format(summary.attendance / 100), Activity, '/students'],
      ] as const).map(([label, value, Icon, to]) => <Link key={label} to={to} className="metric-card">
        <span className="icon-tile"><Icon size={21} aria-hidden="true" /></span>
        <span className="metric-label">{t(label)}</span><strong>{value}</strong>
      </Link>)}
    </div>
    <div className="dashboard-learning">
      <section className="learning-panel"><h3>{t('todaysLessons')}</h3>
        {summary.today.length ? summary.today.map(eventLink) : <Empty message={t('noLessonsDay')} />}
      </section>
      <section className="learning-panel">
        <h3>{t('nextLesson')}</h3>
        {summary.next ? eventLink(summary.next) : <Empty message={t('noNextLesson')} />}
        <h3>{t('needsAttention')}</h3>
        {summary.conflicts > 0 && <Link to="/calendar" className="attention-link">{t('conflictCount', { count: summary.conflicts })}</Link>}
        {summary.unmarked_journals > 0 && <p>{t('unmarkedCount', { count: summary.unmarked_journals })}</p>}
        {summary.unmarked_items.map(eventLink)}
        {summary.conflicts === 0 && summary.unmarked_journals === 0 && <p className="muted">{t('allCaughtUp')}</p>}
      </section>
    </div>
  </section>
}
