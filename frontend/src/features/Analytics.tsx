import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api } from '../api/client'
import type { Insight } from '../api/finance'
import { Empty, PageHeading } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { useWorkspace } from '../layouts/AppLayout'
import { AmountTiles, money, monthName, PeriodFields, Slices, TeacherLinks, useFinanceParams } from './FinanceShared'
import { learningKey, QueryState } from './LearningShared'

const slices = ['teacher_id', 'branch_id', 'format_id'] as const

export function Analytics() {
  return <InsightsPanel dashboard={false} />
}

export function FinanceDashboard() {
  return <InsightsPanel dashboard />
}

function InsightsPanel({ dashboard }: { dashboard: boolean }) {
  const { workspace, account } = useWorkspace()
  const { t, locale } = useLanguage()
  const { search, update, year, month } = useFinanceParams(workspace)
  const params = new URLSearchParams({ year: String(year), month: String(month) })
  if (workspace) {
    params.set('workspace_id', workspace.id)
    for (const key of slices) {
      const value = search.get(key)
      if (value) params.set(key, value)
    }
  }
  const query = useQuery({
    queryKey: [...(workspace ? learningKey(workspace) : ['insights-all', account.id]), 'insights', params.toString()],
    queryFn: ({ signal }) => api<Insight[]>('/insights?' + params, { signal }),
  })
  const row = query.data?.[month - 1]
  const paymentParams = new URLSearchParams(params)
  paymentParams.delete('workspace_id')
  const paymentLink = '/payments?' + paymentParams
  const count = new Intl.NumberFormat(locale, { maximumFractionDigits: 2 })
  const percent = new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 })
  const numeric = (amount: number | null | undefined) => amount == null ? '—' : count.format(amount)
  return <section className="page-stack finance-overview">
    {dashboard ? <h2>{t('financeOverview')}</h2> : <PageHeading title={t('analytics')} description={t('targetPeriod')} />}
    <div className="learning-filters">
      <PeriodFields year={year} month={month} onYear={value => update('year', String(value))} onMonth={value => update('month', String(value))} />
      {workspace && <Slices space={workspace} params={search} update={update} />}
    </div>
    {workspace && dashboard && <TeacherLinks space={workspace} params={search} />}
    <QueryState pending={query.isPending} error={query.error} retry={() => void query.refetch()}>
      {row && <>
        {dashboard && <p className="muted">{t('targetPeriod')}</p>}
        <AmountTiles totals={row} />
        <dl className="finance-totals finance-learning-totals">
          {([
            ['activeStudents', numeric(row.active_students)], ['activePairs', numeric(row.active_pairs)],
            ['activeGroups', numeric(row.active_groups)], ['plannedLessons', numeric(row.planned)],
            ['completedLessons', numeric(row.completed)], ['completedHours', numeric(row.completed_hours)],
            ['attendanceMonth', row.attendance === null ? t('noData') : percent.format(row.attendance / 100)],
            ['debtors', numeric(row.debtors)],
          ] as const).map(([label, value]) => <div key={label}><dt>{t(label)}</dt><dd>{value}</dd></div>)}
        </dl>
        {row.missing > 0 && <p className="notice">{t('missing')} · {count.format(row.missing)}</p>}
        {workspace && <div className="form-actions finance-actions">
          <Link className="button button-primary" to={paymentLink + '&add=1'}>{t('addPayment')}</Link>
          <Link className="button button-secondary" to={paymentLink}>{t('payments')}</Link>
          {row.debtors > 0 && <Link className="button button-secondary" to={paymentLink + '&status=UNPAID'}>{t('UNPAID')}</Link>}
          {row.debtors > 0 && <Link className="button button-secondary" to={paymentLink + '&status=PARTIAL'}>{t('PARTIAL')}</Link>}
        </div>}
      </>}
      {!dashboard && query.data && <div className="finance-charts">
        <MonthlyChart title="financeTrend" columns={['expected', 'received']} rows={query.data}
          value={(item, key) => item.has_finance && (Number(item[key as 'expected' | 'received']) > 0 || !item.missing)
            ? Number(item[key as 'expected' | 'received']) : null} label={value => money(value, locale)} />
        <MonthlyChart title="studentTrend" columns={['activeStudents']} rows={query.data}
          value={item => item.active_students} label={numeric} />
        <MonthlyChart title="attendanceTrend" columns={['attendanceMonth']} rows={query.data}
          value={item => item.attendance} label={value => percent.format(value / 100)} maximum={100} />
        <MonthlyChart title="lessonWorkload" columns={['plannedHours', 'completedHours']} rows={query.data}
          value={(item, key) => item.planned || item.completed ? key === 'plannedHours' ? item.planned_hours : item.completed_hours : null}
          label={numeric} />
      </div>}
    </QueryState>
  </section>
}

function MonthlyChart({ title, columns, rows, value, label, maximum }: {
  title: string; columns: string[]; rows: Insight[]; value: (row: Insight, key: string) => number | null
  label: (value: number) => string; maximum?: number
}) {
  const { t, locale } = useLanguage()
  const data = rows.map((row, index) => ({ month: monthName(index + 1, locale, true), values: columns.map(key => value(row, key)) }))
  const max = maximum ?? Math.max(1, ...data.flatMap(row => row.values.map(item => item ?? 0)))
  return <section className="learning-panel finance-chart">
    <h3>{t(title)}</h3>
    {data.every(row => row.values.every(item => item === null)) ? <Empty message={t('noData')} /> :
      <table aria-label={t(title)}>
        <thead><tr><th scope="col">{t('month')}</th>{columns.map(key => <th scope="col" key={key}>{t(key)}</th>)}</tr></thead>
        <tbody>{data.map(row => <tr key={row.month}>
          <th scope="row">{row.month}</th>
          {row.values.map((item, index) => <td key={columns[index]}>
            {item === null ? <span className="muted">—<span className="sr-only">{t('noData')}</span></span> : <div className={'chart-value chart-series-' + index}>
              <meter aria-label={t(columns[index] ?? title) + ' · ' + row.month} aria-valuetext={label(item)} min={0} max={max} value={item} />
              <span>{label(item)}</span>
            </div>}
          </td>)}
        </tr>)}</tbody>
      </table>}
  </section>
}
