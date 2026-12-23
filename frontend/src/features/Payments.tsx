import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Download, Plus } from 'lucide-react'
import { api, pageSize, type WorkspaceOption } from '../api/client'
import { amountKeys, paymentStatuses, type BillingDetail, type BillingPage, type BillingRow, type Payment } from '../api/finance'
import { Button, Empty, ErrorNote, Field, Modal, PageHeading, Pager, Success, Table } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { dayText, FormActions, learningKey, learningPath, localDay, QueryState, useSave, WorkspacePage } from './LearningShared'
import { AmountTiles, money, monthName, monthNumbers, PaymentBadge, PeriodFields, periodFor, Slices, useFinanceParams } from './FinanceShared'

const financeFilters = ['q', 'status', 'teacher_id', 'branch_id', 'format_id', 'unit_id']
type Selection = { id: string; name: string; year: number; month: number }
type PaymentAction = { type: 'add' | 'adjust' } | { type: 'correct' | 'void'; payment: Payment }

export function Payments() {
  return <WorkspacePage>{space => <PaymentDirectory key={space.id} space={space} />}</WorkspacePage>
}

function PaymentDirectory({ space }: { space: WorkspaceOption }) {
  const { t, locale } = useLanguage()
  const { search, update, year, month } = useFinanceParams(space)
  const [detail, setDetail] = useState<Selection | null>(null)
  const yearly = search.get('view') === 'year'
  const quick = search.get('add') === '1'
  const page = Math.max(0, Math.min(100000, Math.trunc(Number(search.get('page')) || 0)))
  const params = new URLSearchParams({ year: String(year), month: String(month) })
  for (const key of financeFilters) {
    const value = search.get(key)
    if (value) params.set(key, value)
  }
  const base = learningPath(space) + '/payments'
  const query = useQuery({
    queryKey: [...learningKey(space), 'payments', params.toString(), yearly, page],
    queryFn: ({ signal }) => api<BillingPage>(base + '?' + params + '&yearly=' + yearly + '&limit=' + pageSize + '&offset=' + page * pageSize, { signal }),
  })
  const open = (id: string, name: string, targetMonth: number) => setDetail({ id, name, year, month: targetMonth })
  const items = query.data?.items ?? []
  return <section className="page-stack">
    <PageHeading title={t('payments')} description={t('targetPeriod')}
      action={(space.role === 'ADMIN' || space.kind === 'PERSONAL') ?
        <Link className="button button-secondary" to="/groups?view=formats">{t('tariffs')}</Link> : undefined} />
    <div className="learning-tabs">
      <Button aria-pressed={!yearly} onClick={() => update('view', '')}>{t('monthlyList')}</Button>
      <Button aria-pressed={yearly} onClick={() => update('view', 'year')}>{t('annualMatrix')}</Button>
    </div>
    {quick && <p className="notice">{t('selectPaymentStudent')}</p>}
    <div className="learning-filters">
      <PeriodFields year={year} month={month} showMonth={!yearly}
        onYear={value => update('year', String(value))} onMonth={value => update('month', String(value))} />
      <Field label={t('searchName')}><input type="search" maxLength={200} value={search.get('q') ?? ''}
        onChange={event => update('q', event.target.value)} /></Field>
      <Field label={t('status')}><select value={search.get('status') ?? ''} onChange={event => update('status', event.target.value)}>
        <option value="">{t('all')}</option>{paymentStatuses.map(status => <option key={status} value={status}>{t(status)}</option>)}
      </select></Field>
      <Slices space={space} params={search} update={update} units />
    </div>
    {!yearly && <div className="form-actions finance-actions">
      {(['csv', 'xlsx'] as const).map(kind => <a key={kind} className="button button-secondary"
        href={'/api/v1' + base + '/export/' + kind + '?' + params + '&locale=' + locale} download>
        <Download aria-hidden="true" size={16} />{t(kind === 'csv' ? 'exportCsv' : 'exportXlsx')}
      </a>)}
    </div>}
    <QueryState pending={query.isPending} error={query.error} retry={() => void query.refetch()}>
      {query.data && <AmountTiles totals={query.data.totals} />}
      {!items.length ? <Empty message={t('noStatements')} /> : yearly ?
        <div className="table-panel finance-matrix" tabIndex={0} aria-label={t('annualMatrix')}>
          <table><thead><tr><th scope="col">{t('students')}</th>
            {monthNumbers.map(value => <th key={value} scope="col">{monthName(value, locale, true)}</th>)}
          </tr></thead><tbody>{items.flatMap(row => 'cells' in row ? [
            <tr key={row.student_id}><th scope="row">{row.name}</th>{monthNumbers.map(value => <td key={value}>
              <Button variant="ghost" aria-label={row.name + '. ' + t('openPaymentMonth', { month: monthName(value, locale) }) +
                (row.cells[value] ? '. ' + t(row.cells[value].status) : '')}
                onClick={() => open(row.student_id, row.name, value)}>
                {row.cells[value] ? <PaymentBadge status={row.cells[value].status} /> : '—'}
              </Button>
            </td>)}</tr>,
          ] : [])}</tbody></table>
        </div> :
        <Table label={t('monthlyList')} records={items.flatMap(row => 'status' in row ? [{ ...row, id: row.student_id }] : [])}
          columns={[
            { header: t('students'), render: row => <Button variant="ghost" className="text-action" onClick={() => open(row.id, row.name, month)}>{row.name}</Button> },
            { header: t('format_id'), render: row => [row.preset && row.format?.toUpperCase() === row.preset ? t('format_' + row.preset) : row.format, row.unit].filter(Boolean).join(' · ') || '—' },
            ...amountKeys.map(key => ({ header: t(key), render: (row: BillingRow) =>
              row.status === 'MISSING_TARIFF' && key === 'surplus' ? '—' : money(row[key], locale) })),
            { header: t('status'), render: row => <PaymentBadge status={row.status} /> },
            { header: t('actions'), actions: true, render: row => <Button onClick={() => open(row.id, row.name, month)}><Plus size={15} />{t('addPayment')}</Button> },
          ]} />}
      <Pager index={page} more={query.data?.has_more ?? false} move={value => update('page', String(value), false)} />
    </QueryState>
    {detail && <Modal title={detail.name + ' · ' + monthName(detail.month, locale) + ' ' + detail.year} onClose={() => setDetail(null)}>
      <PaymentDetails space={space} id={detail.id} year={detail.year} month={detail.month} quick={quick} />
    </Modal>}
  </section>
}

export function StudentPayments({ space, id }: { space: WorkspaceOption; id: string }) {
  const { year: currentYear, month: currentMonth } = periodFor(space)
  const [year, setYear] = useState(currentYear)
  const [month, setMonth] = useState(currentMonth)
  return <div className="form-stack">
    <div className="learning-filters"><PeriodFields year={year} month={month} onYear={setYear} onMonth={setMonth} /></div>
    <PaymentDetails key={year + '/' + month} space={space} id={id} year={year} month={month} />
  </div>
}

function PaymentDetails({ space, id, year, month, quick = false }: {
  space: WorkspaceOption; id: string; year: number; month: number; quick?: boolean
}) {
  const { t, locale } = useLanguage()
  const [action, setAction] = useState<PaymentAction | null>(quick ? { type: 'add' } : null)
  const [saved, setSaved] = useState(false)
  const path = learningPath(space) + '/students/' + id + '/payments/' + year + '/' + month
  const detail = useQuery({
    queryKey: [...learningKey(space), 'payment-detail', id, year, month],
    queryFn: ({ signal }) => api<BillingDetail>(path, { signal }),
  })
  const open = (next: PaymentAction) => { setAction(next); setSaved(false) }
  const row = detail.data
  return <QueryState pending={detail.isPending} error={detail.error} retry={() => void detail.refetch()}>
    {row && <div className="form-stack">
      <div><PaymentBadge status={row.status} /></div>
      {row.status === 'MISSING_TARIFF' && <p className="notice">{t('tariffAmountMissing')}</p>}
      <AmountTiles totals={row} unknown={row.status === 'MISSING_TARIFF'} />
      {saved && <Success>{t('saved')}</Success>}
      {action ? <PaymentEditor key={action.type + ('payment' in action ? action.payment.id : '')}
        space={space} path={path} action={action} close={() => setAction(null)}
        done={() => { setAction(null); setSaved(true) }} /> : <div className="form-actions finance-actions">
        <Button variant="primary" onClick={() => open({ type: 'add' })}>{t('addPayment')}</Button>
        {(space.role === 'ADMIN' || space.kind === 'PERSONAL') &&
          <Button onClick={() => open({ type: 'adjust' })}>{t('adjustCharge')}</Button>}
      </div>}
      <section>
        <h3>{t('charges')}</h3>
        {!row.charges.length ? <p className="muted">{t('NO_CHARGES')}</p> : <ul className="finance-history">
          {row.charges.map(charge => <li key={charge.id}>
            <strong>{t(charge.kind)} · {money(charge.amount, locale)}</strong>
            <span>{dayText(charge.service_on, locale)}{!charge.active && ' · ' + t('chargeDisabled')}</span>
            {charge.reason && <p>{charge.reason}</p>}
            {charge.changes.map(change => <small key={change.at}>
              {dayText(localDay(change.at, space.timezone), locale)} · {t(change.active ? 'attendanceAdded' : 'attendanceRemoved')}
            </small>)}
          </li>)}
        </ul>}
      </section>
      <section>
        <h3>{t('paymentHistory')}</h3>
        {!row.payments.length ? <p className="muted">{t('noStatements')}</p> : <ul className="finance-history">
          {row.payments.map(payment => <li key={payment.id}>
            <strong>{money(payment.amount, locale)} · {dayText(payment.paid_on, locale)}</strong>
            {payment.comment && <p>{payment.comment}</p>}
            {payment.voided_at ? <span>{t('voidedPayment')} · {dayText(localDay(payment.voided_at, space.timezone), locale)} · {payment.void_reason}</span>
              : <div className="form-actions finance-actions">
                <Button disabled={!!action} onClick={() => open({ type: 'correct', payment })}>{t('correctPayment')}</Button>
                <Button disabled={!!action} onClick={() => open({ type: 'void', payment })}>{t('voidPayment')}</Button>
              </div>}
          </li>)}
        </ul>}
      </section>
    </div>}
  </QueryState>
}

function PaymentEditor({ space, path, action, close, done }: {
  space: WorkspaceOption; path: string; action: PaymentAction; close: () => void; done: () => void
}) {
  const { t } = useLanguage()
  const original = 'payment' in action ? action.payment : null
  const today = localDay(new Date(), space.timezone)
  const [requestId, setRequestId] = useState(() => crypto.randomUUID())
  const [amount, setAmount] = useState(original?.amount ?? '')
  const [paidOn, setPaidOn] = useState(original?.paid_on ?? today)
  const [comment, setComment] = useState(original?.comment ?? '')
  const [reason, setReason] = useState('')
  const types = { add: 'addPayment', adjust: 'adjustCharge', correct: 'correctPayment', void: 'voidPayment' }
  const save = useSave(space, async () => {
    if (action.type === 'void') return api(path + '/' + action.payment.id + '/void', { method: 'POST', body: { reason } })
    if (action.type === 'adjust') return api(path + '/adjustments', { method: 'POST', body: { request_id: requestId, amount, reason } })
    const body = { request_id: requestId, amount, paid_on: paidOn, comment }
    return action.type === 'correct' ? api(path + '/' + action.payment.id, { method: 'PUT', body: { ...body, reason } })
      : api(path, { method: 'POST', body })
  }, done)
  const edit = (set: (value: string) => void, value: string) => {
    set(value)
    setRequestId(crypto.randomUUID())
  }
  return <form className="form-stack finance-editor" onSubmit={event => { event.preventDefault(); save.mutate() }}>
    <h3>{t(types[action.type])}</h3>
    {action.type !== 'add' && <p>{t(action.type === 'adjust' ? 'adjustHint' : action.type === 'correct' ? 'correctionHint' : 'voidConfirm')}</p>}
    <ErrorNote error={save.error} />
    {action.type !== 'void' && <Field label={t('amount')}><input required type="number" step="0.01" max="9999999999.99"
      min={action.type === 'adjust' ? '-9999999999.99' : '0.01'} value={amount} onChange={event => edit(setAmount, event.target.value)} /></Field>}
    {(action.type === 'add' || action.type === 'correct') && <>
      <Field label={t('paid_on')}><input required type="date" max={today} value={paidOn} onChange={event => edit(setPaidOn, event.target.value)} /></Field>
      <Field label={t('comment')}><textarea maxLength={500} value={comment} onChange={event => edit(setComment, event.target.value)} /></Field>
    </>}
    {action.type !== 'add' && <Field label={t('reason')}><textarea required maxLength={500} value={reason} onChange={event => edit(setReason, event.target.value)} /></Field>}
    <FormActions close={close} busy={save.isPending} />
  </form>
}
