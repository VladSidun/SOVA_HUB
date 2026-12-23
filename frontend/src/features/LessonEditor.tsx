import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { AlertTriangle } from 'lucide-react'
import { api, ApiError, getChoices, type WorkspaceOption } from '../api/client'
import type { Choices, Lesson, LessonInput, Mode, ScheduleWarning, Student, Unit } from '../api/learning'
import { Button, ErrorNote, Field, Modal } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { dayText, FormActions, learningKey, learningPath, localDay, PlacementFields, studentName, timeText, useSave } from './LearningShared'

function weekday(day: string) {
  return (new Date(day + 'T12:00:00Z').getUTCDay() + 6) % 7
}

function closingTime(start: string) {
  const hour = Number(start.slice(0, 2))
  return hour < 23 ? String(hour + 1).padStart(2, '0') + start.slice(2) : '23:59'
}

export function LessonEditor({ space, choices, day, hour, event, close, saved }: {
  space: WorkspaceOption; choices: Choices; day: string; hour?: string; event?: Lesson
  close: () => void; saved: (event: Lesson) => void
}) {
  const { t, locale } = useLanguage()
  const [data, setData] = useState<LessonInput>(() => {
    const starts = hour || space.opens_at.slice(0, 5)
    return {
      title: event?.title ?? '', day, start_time: event?.start_time ?? starts, end_time: event?.end_time ?? closingTime(starts),
      student_id: event?.student_id ?? null, unit_id: event?.unit_id ?? null, mode: event?.mode ?? 'ONLINE',
      teacher_id: event?.teacher_id ?? null, branch_id: event?.branch_id ?? null, room_id: event?.room_id ?? null,
      description: event?.description ?? '', online_url: event?.online_url ?? null, scope: 'one',
      weekdays: event?.weekdays ?? [], until: event?.until ?? null, confirm_conflicts: false, adjustment: null,
    }
  })
  const [target, setTarget] = useState(event?.unit_id ? 'unit' : 'student')
  const [repeat, setRepeat] = useState(!!event?.series_id)
  const [attempt, setAttempt] = useState<LessonInput | null>(null)
  const [timeError, setTimeError] = useState(false)
  const [repeatError, setRepeatError] = useState(false)
  const path = learningPath(space)
  const params = new URLSearchParams()
  if (data.teacher_id) params.set('teacher_id', data.teacher_id)
  if (data.branch_id) params.set('branch_id', data.branch_id)
  const ready = space.kind === 'PERSONAL' || !!data.branch_id
  const students = useQuery({
    queryKey: [...learningKey(space), 'lessonStudents', params.toString()],
    queryFn: ({ signal }) => getChoices<Student>(path + '/students?' + params + '&status=ACTIVE&grouping=individual', signal),
    enabled: ready && target === 'student',
  })
  const units = useQuery({
    queryKey: [...learningKey(space), 'lessonUnits', params.toString()],
    queryFn: ({ signal }) => getChoices<Unit>(path + '/units?' + params + '&state=active', signal),
    enabled: ready && target === 'unit',
  })
  const mutation = useSave(space, (body: LessonInput) => api<Lesson>(path + '/lessons' + (event ? '/' + event.id : ''),
    { method: event ? 'PUT' : 'POST', body }), saved)
  const choiceError = target === 'student' ? students.error : units.error
  const warning = mutation.error instanceof ApiError && mutation.error.code === 'schedule_conflict'
    ? mutation.error.details as ScheduleWarning : null
  const errors = mutation.error instanceof ApiError ? mutation.error.fields : {}
  const update = (patch: Partial<LessonInput>) => {
    setData(previous => ({ ...previous, ...patch, adjustment: null }))
    setTimeError(false)
    setRepeatError(false)
  }
  const submit = (request: LessonInput) => {
    setAttempt(request)
    mutation.mutate(request)
  }
  const options = target === 'unit' ? units.data?.filter(unit => unit.member_count > 0).map(unit => ({ id: unit.id, name: unit.name }))
    : students.data?.map(student => ({ id: student.id, name: studentName(student) }))
  const targetId = target === 'unit' ? data.unit_id : data.student_id
  const showRepeat = (!event && repeat) || (event?.series_id && data.scope === 'future')
  return <Modal title={t(event ? 'editLesson' : 'addLesson')} onClose={close} busy={mutation.isPending}>
    {warning && attempt ? <div className="form-stack">
      <div className="notice learning-warning" role="alert"><AlertTriangle size={22} aria-hidden="true" /><strong>{t('schedule_conflict')}</strong></div>
      <ul className="record-list">{warning.warnings.slice(0, 6).map(item => <li key={item.starts_at}>
        <strong>{dayText(localDay(item.starts_at, space.timezone), locale)} · {timeText(item.starts_at, space.timezone, locale)} – {timeText(item.ends_at, space.timezone, locale)}</strong>
        <span>{item.reasons.map(reason => t('conflict_' + reason)).join(' · ')}</span></li>)}</ul>
      {warning.warnings.length > 6 && <p>{t('moreConflicts', { count: warning.warnings.length - 6 })}</p>}
      {warning.series && <p>{t('seriesCheck', { date: dayText(warning.checked_through, locale) })}</p>}
      <h3>{t('alternatives')}</h3>
      {warning.alternatives.length ? <ul className="record-list">{warning.alternatives.map(choice =>
        <li key={choice.starts_at + (choice.room_id ?? '')} className="record-line">
          <div><strong>{dayText(choice.day, locale)} · {choice.start_time}–{choice.end_time}</strong>
            {choice.room_id && <span>{choices.rooms.find(room => room.id === choice.room_id)?.name}</span>}
            <span>{t(choice.reason)}</span></div>
          <Button disabled={mutation.isPending} onClick={() => {
            const patch = { day: choice.day, start_time: choice.start_time, end_time: choice.end_time, room_id: choice.room_id }
            if (warning.series) {
              const adjustment = { ...patch, recurrence_date: warning.recurrence_date }
              setData({ ...attempt, adjustment, confirm_conflicts: false })
              submit({ ...attempt, adjustment, confirm_conflicts: false })
            } else {
              const request = { ...attempt, ...patch, confirm_conflicts: false }
              setData(request)
              submit(request)
            }
          }}>{t('useSlot')}</Button>
        </li>)}</ul> : <p>{t('noAlternatives')}</p>}
      <div className="form-actions">
        <Button disabled={mutation.isPending} onClick={() => mutation.reset()}>{t('changeLesson')}</Button>
        <Button variant="primary" disabled={mutation.isPending}
          onClick={() => submit({ ...attempt, confirm_conflicts: true })}>{t('saveConflict')}</Button>
      </div>
    </div> : <form className="form-stack" onSubmit={submitEvent => {
      submitEvent.preventDefault()
      if (data.start_time >= data.end_time) { setTimeError(true); return }
      if (showRepeat && !data.weekdays.includes(weekday(data.day))) {
        setRepeatError(true)
        return
      }
      submit({ ...data, title: data.title.trim(), weekdays: showRepeat ? data.weekdays : [],
        until: showRepeat ? data.until : null, confirm_conflicts: false })
    }}>
      <ErrorNote error={mutation.error ?? choiceError} />
      <Field label={t('lessonTitle')} error={errors.title}><input required maxLength={120} value={data.title}
        onChange={change => update({ title: change.target.value })} /></Field>
      <div className="learning-form">
        <PlacementFields space={space} choices={choices} value={data} errors={errors}
          onChange={value => update({ ...value, student_id: null, unit_id: null, room_id: null })} />
        <Field label={t('lessonTarget')}><select value={target} onChange={change => {
          setTarget(change.target.value); update({ student_id: null, unit_id: null })
        }}><option value="student">{t('student')}</option><option value="unit">{t('pairOrGroup')}</option></select></Field>
        <Field label={t(target === 'unit' ? 'unit_id' : 'student')}>
          <select required value={targetId ?? ''} onChange={change => update(target === 'unit'
            ? { unit_id: change.target.value || null } : { student_id: change.target.value || null })}>
            <option value="">{t(target === 'unit' ? 'selectUnit' : 'selectStudent')}</option>
            {targetId && !options?.some(item => item.id === targetId) && <option value={targetId}>{t('currentTarget')}</option>}
            {options?.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select>
        </Field>
        <Field label={t('lessonDay')} error={errors.day}><input required type="date" min="1900-01-01" max="9998-12-20"
          value={data.day} onChange={change => update({ day: change.target.value })} /></Field>
        <Field label={t('lessonMode')}><select value={data.mode} onChange={change => update({ mode: change.target.value as Mode, room_id: null, online_url: null })}>
          <option value="ONLINE">{t('ONLINE')}</option><option value="OFFLINE">{t('OFFLINE')}</option>
        </select></Field>
        <Field label={t('startsAt')} error={errors.start_time}><input required type="time" value={data.start_time} onChange={change => update({ start_time: change.target.value })} /></Field>
        <Field label={t('endsAt')} error={timeError ? 'lesson_time_order' : errors.end_time}><input required type="time" value={data.end_time}
          onChange={change => update({ end_time: change.target.value })} /></Field>
        {data.mode === 'OFFLINE' ? <Field label={t('room')} error={errors.room_id}>
          <select required value={data.room_id ?? ''} onChange={change => update({ room_id: change.target.value || null })}>
            <option value="">{t('selectRoom')}</option>
            {choices.rooms.filter(room => room.branch_id === data.branch_id && (room.active || room.id === data.room_id)).map(room =>
              <option value={room.id} key={room.id}>{room.name}</option>)}
          </select>
        </Field> : <Field label={t('onlineLink')} error={errors.online_url}><input type="url" pattern="https?://.+" maxLength={2048}
          value={data.online_url ?? ''} onChange={change => update({ online_url: change.target.value || null })} /></Field>}
        {event?.series_id && <Field label={t('changeScope')}><select value={data.scope} onChange={change => update({
          scope: change.target.value as LessonInput['scope'], day: change.target.value === 'future' ? event.recurrence_date ?? event.day : event.day,
        })}><option value="one">{t('thisLesson')}</option><option value="future">{t('thisAndFuture')}</option></select></Field>}
      </div>
      {!event && <label className="check-field"><input type="checkbox" checked={repeat} onChange={change => {
        setRepeat(change.target.checked); update({ weekdays: change.target.checked && data.day ? [weekday(data.day)] : [] })
      }} />{t('weekly')}</label>}
      {showRepeat && <fieldset className="repeat-field">
        <legend>{t('repeatLesson')}</legend><div className="learning-tabs">
          {Array.from({ length: 7 }, (_, index) => <label className="check-field" key={index}>
            <input type="checkbox" checked={data.weekdays.includes(index)} onChange={change => update({
              weekdays: change.target.checked ? [...data.weekdays, index] : data.weekdays.filter(day => day !== index),
            })} />{dayText('2024-01-0' + (index + 1), locale, { weekday: 'short' })}
          </label>)}
        </div>
        {repeatError && <p className="field-error" role="alert">{t('recurrence_invalid')}</p>}
        <Field label={t('repeatUntil')} hint={t('horizonHint')}><input type="date" min={data.day} value={data.until ?? ''}
          onChange={change => update({ until: change.target.value || null })} /></Field>
      </fieldset>}
      <Field label={t('lessonDescription')}><textarea rows={3} maxLength={4000} value={data.description} onChange={change => update({ description: change.target.value })} /></Field>
      <FormActions close={close} busy={mutation.isPending} />
    </form>}
  </Modal>
}
