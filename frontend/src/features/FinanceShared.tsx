import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { amountKeys, type Amounts, type PaymentStatus } from '../api/finance'
import type { WorkspaceOption } from '../api/client'
import { Field } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { dayText, formatName, localDay, QueryState, useChoices, useFormats, useUnits } from './LearningShared'
import type { ReactNode } from 'react'

export const monthNumbers = Array.from({ length: 12 }, (_, index) => index + 1)

export function money(amount: string | number, locale: string) {
  return new Intl.NumberFormat(locale, { style: 'currency', currency: 'UAH' }).format(Number(amount))
}

export function monthName(month: number, locale: string, short = false) {
  return dayText('2020-' + String(month).padStart(2, '0') + '-01', locale, { month: short ? 'short' : 'long' })
}

export function periodFor(space?: WorkspaceOption) {
  const today = localDay(new Date(), space?.timezone ?? 'Europe/Kyiv')
  return { year: Number(today.slice(0, 4)), month: Number(today.slice(5, 7)) }
}

export function useFinanceParams(space?: WorkspaceOption) {
  const [search, setSearch] = useSearchParams()
  const current = periodFor(space)
  const year = Number(search.get('year'))
  const month = Number(search.get('month'))
  const period = {
    year: Number.isInteger(year) && year >= 2 && year <= 9998 ? year : current.year,
    month: Number.isInteger(month) && month >= 1 && month <= 12 ? month : current.month,
  }
  const update = (key: string, value: string, resetPage = true) => setSearch(previous => {
    const next = new URLSearchParams(previous)
    if (value) next.set(key, value)
    else next.delete(key)
    if (resetPage) next.delete('page')
    return next
  }, { replace: true })
  return { search, update, ...period }
}

export function PeriodFields({ year, month, onYear, onMonth, showMonth = true }: {
  year: number; month: number; onYear: (value: number) => void; onMonth: (value: number) => void; showMonth?: boolean
}) {
  const { t, locale } = useLanguage()
  const [input, setInput] = useState(String(year))
  return <>
    <Field label={t('year')}><input type="number" min={2} max={9998} step={1} value={input} onChange={event => {
      const value = event.target.value
      setInput(value)
      if (value.length === 4 && Number(value) >= 2 && Number(value) <= 9998) onYear(Number(value))
    }} onBlur={() => {
      const value = Number(input)
      if (Number.isInteger(value) && value >= 2 && value <= 9998) onYear(value)
      else setInput(String(year))
    }} /></Field>
    {showMonth && <Field label={t('month')}><select value={month} onChange={event => onMonth(Number(event.target.value))}>
      {monthNumbers.map(value => <option key={value} value={value}>{monthName(value, locale)}</option>)}
    </select></Field>}
  </>
}

export function Slices({ space, params, update, units = false }: {
  space: WorkspaceOption; params: URLSearchParams; update: (key: string, value: string) => void; units?: boolean
}) {
  const { t } = useLanguage()
  const choices = useChoices(space)
  const formats = useFormats(space)
  const unitChoices = useUnits(space, '?state=all')
  const select = (key: string, label: string, options: { id: string; name: ReactNode }[]) =>
    <Field label={t(label)}><select value={params.get(key) ?? ''} onChange={event => update(key, event.target.value)}>
      <option value="">{t('all')}</option>
      {options.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
    </select></Field>
  return <QueryState pending={choices.isPending || formats.isPending || (units && unitChoices.isPending)}
    error={choices.error ?? formats.error ?? (units ? unitChoices.error : null)}
    retry={() => { void choices.refetch(); void formats.refetch(); if (units) void unitChoices.refetch() }}>
    {space.role === 'ADMIN' && select('teacher_id', 'teacher', choices.data?.teachers ?? [])}
    {space.kind === 'SCHOOL' && select('branch_id', 'branch', choices.data?.branches ?? [])}
    {select('format_id', 'format_id', (formats.data ?? []).map(format => ({ id: format.id, name: formatName(format, t) })))}
    {units && select('unit_id', 'unit_id', unitChoices.data ?? [])}
  </QueryState>
}

export function PaymentBadge({ status }: { status: PaymentStatus }) {
  const { t } = useLanguage()
  return <span className={'status finance-status finance-' + status.toLowerCase()}>{t(status)}</span>
}

export function AmountTiles({ totals, unknown = false }: { totals: Amounts; unknown?: boolean }) {
  const { t, locale } = useLanguage()
  return <dl className="finance-totals">
    {amountKeys.map(key => <div key={key}><dt>{t(key)}</dt>
      <dd>{unknown && key === 'surplus' ? '—' : money(totals[key], locale)}</dd>
    </div>)}
  </dl>
}

export function TeacherLinks({ space, params }: { space: WorkspaceOption; params: URLSearchParams }) {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const teacher = params.get('teacher_id')
  if (!teacher || space.role !== 'ADMIN') return null
  return <div className="form-actions finance-actions">
    {(['students', 'groups', 'calendar'] as const).map(path =>
      <button key={path} type="button" className="button button-secondary"
        onClick={() => navigate('/' + path + '?teacher_id=' + encodeURIComponent(teacher))}>
        {t(path === 'groups' ? 'groupsFormats' : path)}
      </button>)}
  </div>
}
