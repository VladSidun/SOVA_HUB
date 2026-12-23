import { AlertTriangle } from 'lucide-react'
import { useMutation, useQuery } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { api, getChoices, type WorkspaceOption } from '../api/client'
import type { Choices, EventSummary, Format, Placement, Unit } from '../api/learning'
import { queryClient } from '../app/session'
import { Button, Empty, ErrorNote, Field, Loading } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { useWorkspace } from '../layouts/AppLayout'

export const statuses = ['ACTIVE', 'PAUSED', 'ARCHIVED'] as const
export const marks = ['NOT_MARKED', 'PRESENT', 'ABSENT', 'LATE', 'RESCHEDULED'] as const
export const learningKey = (space: WorkspaceOption) => ['learning', space.id]
export const learningPath = (space: WorkspaceOption) => '/workspaces/' + space.id

export function WorkspacePage({ children }: { children: (space: WorkspaceOption) => ReactNode }) {
  const { workspace, spaces, selectWorkspace } = useWorkspace()
  const { t } = useLanguage()
  if (workspace) return children(workspace)
  const first = spaces[0]
  return <Empty message={t('selectLearningWorkspace')} action={first
    ? <Button onClick={() => selectWorkspace(first.id)}>{first.name}</Button> : undefined} />
}

export function useChoices(space: WorkspaceOption) {
  return useQuery({
    queryKey: [...learningKey(space), 'choices'],
    queryFn: ({ signal }) => api<Choices>(learningPath(space) + '/learning-options', { signal }),
  })
}

export function useFormats(space: WorkspaceOption) {
  return useQuery({
    queryKey: [...learningKey(space), 'formats'],
    queryFn: ({ signal }) => getChoices<Format>(learningPath(space) + '/formats', signal),
  })
}

export function useUnits(space: WorkspaceOption, filters = '') {
  return useQuery({
    queryKey: [...learningKey(space), 'unitChoices', filters],
    queryFn: ({ signal }) => getChoices<Unit>(learningPath(space) + '/units' + filters, signal),
  })
}

export function useSave<T, D>(space: WorkspaceOption, save: (data: D) => Promise<T>, onSuccess?: (result: T) => void) {
  return useMutation({
    mutationFn: save,
    onSuccess: result => {
      void queryClient.invalidateQueries({ queryKey: learningKey(space) })
      void queryClient.invalidateQueries({ queryKey: ['insights-all'] })
      onSuccess?.(result)
    },
  })
}

export function QueryState({ pending, error, retry, children }: {
  pending: boolean; error: unknown; retry?: () => void; children: ReactNode
}) {
  if (pending) return <Loading />
  if (error) return <ErrorNote error={error} retry={retry} />
  return children
}

export function formatName(format: Format | undefined, t: (key: string) => string) {
  if (!format) return '—'
  if (format.preset && format.name.toUpperCase() === format.preset) return t('format_' + format.preset)
  return format.name
}

export function studentName(student: { first_name: string; last_name: string; middle_name: string }) {
  return [student.last_name, student.first_name, student.middle_name].filter(Boolean).join(' ')
}

export function localDay(value: string | Date, timeZone: string) {
  const parts = new Intl.DateTimeFormat('en', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' })
    .formatToParts(new Date(value))
  return ['year', 'month', 'day'].map(key => parts.find(part => part.type === key)?.value).join('-')
}

export function dayText(day: string, locale: string, options: Intl.DateTimeFormatOptions = { dateStyle: 'medium' }) {
  return new Intl.DateTimeFormat(locale, { ...options, timeZone: 'UTC' }).format(new Date(day + 'T12:00:00Z'))
}

export function timeText(value: string, zone: string, locale: string) {
  return new Intl.DateTimeFormat(locale, { timeZone: zone, hour: '2-digit', minute: '2-digit' }).format(new Date(value))
}

export function PlacementFields({ space, choices, value, onChange, errors = {} }: {
  space: WorkspaceOption; choices: Choices; value: Placement; onChange: (value: Placement) => void
  errors?: Record<string, string | undefined>
}) {
  const { t } = useLanguage()
  if (space.kind === 'PERSONAL') return null
  const admin = space.role === 'ADMIN'
  const teacher = choices.teachers.find(item => item.id === value.teacher_id) ?? (!admin ? choices.teachers[0] : undefined)
  return <>
    {admin && <Field label={t('teacher')} error={errors.teacher_id}>
      <select required value={value.teacher_id ?? ''} onChange={event => onChange({ teacher_id: event.target.value || null, branch_id: null })}>
        <option value="">{t('selectTeacher')}</option>
        {choices.teachers.filter(item => item.active || item.id === value.teacher_id).map(item =>
          <option key={item.id} value={item.id}>{item.name}</option>)}
      </select>
    </Field>}
    <Field label={t('branch')} error={errors.branch_id}>
      <select required value={value.branch_id ?? ''} onChange={event => onChange({ ...value, branch_id: event.target.value || null })}>
        <option value="">{t('selectBranch')}</option>
        {choices.branches.filter(branch => (branch.active && (!admin || teacher?.branch_ids.includes(branch.id)))
          || branch.id === value.branch_id).map(branch =>
          <option value={branch.id} key={branch.id}>{branch.name}</option>)}
      </select>
    </Field>
  </>
}

export function FormActions({ close, busy, action }: { close: () => void; busy: boolean; action?: string }) {
  const { t } = useLanguage()
  return <div className="form-actions">
    <Button onClick={close} disabled={busy}>{t('cancel')}</Button>
    <Button variant="primary" type="submit" disabled={busy}>{action ?? t('save')}</Button>
  </div>
}

export function EventInfo({ event, zone, compact = false }: { event: EventSummary; zone: string; compact?: boolean }) {
  const { t, locale } = useLanguage()
  const hasConflict = event.conflicts.length > 0
  return <>
    <span>{timeText(event.starts_at, zone, locale)}{compact ? '–' : ' – '}{timeText(event.ends_at, zone, locale)}</span>
    <strong>{event.title ?? t('sharedLesson')}</strong>
    {!compact && (event.target || event.room || event.teacher) &&
      <small>{[event.target, event.room, event.teacher].filter(Boolean).join(' · ')}</small>}
    {(!compact || !hasConflict) && <small>{t(event.status)}{event.roster_empty && ' · ' + t('noMembers')}</small>}
    {hasConflict && <small className="calendar-warning">
      <AlertTriangle size={compact ? 10 : 14} aria-hidden="true" />{t(compact ? 'conflictShort' : 'conflictLabel')}
    </small>}
  </>
}
