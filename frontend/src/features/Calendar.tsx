import { useState, type CSSProperties } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { ChevronLeft, ChevronRight, Plus } from 'lucide-react'
import { api, type WorkspaceOption } from '../api/client'
import type { Choices, EventSummary, Lesson } from '../api/learning'
import { Button, Empty, ErrorNote, Field, Modal, PageHeading, Success } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { dayText, EventInfo, learningKey, learningPath, localDay, QueryState, timeText, useChoices, useSave, WorkspacePage } from './LearningShared'
import { LessonEditor } from './LessonEditor'
import { LessonJournal } from './LessonJournal'

export function Calendar() {
  return <WorkspacePage>{space => <CalendarWorkspace key={space.id} space={space} />}</WorkspacePage>
}

function plusDays(day: string, amount: number) {
  const date = new Date(day + 'T12:00:00Z')
  date.setUTCDate(date.getUTCDate() + amount)
  return date.toISOString().slice(0, 10)
}

function startOfWeek(day: string) {
  return plusDays(day, -((new Date(day + 'T12:00:00Z').getUTCDay() + 6) % 7))
}

function clockMinutes(value: string, zone: string) {
  const time = new Intl.DateTimeFormat('en-GB', { timeZone: zone, hour: '2-digit', minute: '2-digit', hourCycle: 'h23' }).format(new Date(value))
  const [hour = 0, minute = 0] = time.split(':').map(Number)
  return hour * 60 + minute
}

function clockLabel(minutes: number) {
  return String(Math.floor(minutes / 60)).padStart(2, '0') + ':' + String(minutes % 60).padStart(2, '0')
}

function CalendarWorkspace({ space }: { space: WorkspaceOption }) {
  const { t, locale } = useLanguage()
  const [params, setParams] = useSearchParams()
  const today = localDay(new Date(), space.timezone)
  const start = params.get('day')
  const [day, setDay] = useState(start && /^\d{4}-\d{2}-\d{2}$/.test(start) && !isNaN(Date.parse(start)) ? start : today)
  const [shared, setShared] = useState(false)
  const [teacher, setTeacher] = useState(params.get('teacher_id') ?? '')
  const [branch, setBranch] = useState('')
  const [room, setRoom] = useState('')
  const [success, setSuccess] = useState(false)
  const [draftHour, setDraftHour] = useState('')
  const [publicEvent, setPublicEvent] = useState<EventSummary | null>(null)
  const choices = useChoices(space)
  const first = startOfWeek(day)
  const last = plusDays(first, 6)
  const days = Array.from({ length: 7 }, (_, index) => plusDays(first, index))
  const filters = new URLSearchParams({ first, last, shared: String(shared) })
  if (teacher) filters.set('teacher_id', teacher)
  if (branch) filters.set('branch_id', branch)
  if (room) filters.set('room_id', room)
  const query = useQuery({
    queryKey: [...learningKey(space), 'calendar', filters.toString()],
    queryFn: ({ signal }) => api<EventSummary[]>(learningPath(space) + '/calendar?' + filters, { signal }),
  })
  const events = query.data ?? []
  const selected = params.get('lesson')
  const openEvent = (event: EventSummary) => {
    if (event.editable) setParams({ lesson: event.id, day })
    else setPublicEvent(event)
  }
  const close = () => setParams({ day })
  const newLesson = (date: string, hour = '') => { setDay(date); setDraftHour(hour); setParams({ new: '1', day: date }) }
  const saved = (lesson: Lesson) => {
    setDay(lesson.day)
    setParams({ day: lesson.day })
    setSuccess(true)
  }
  const hourMin = Math.min(Number(space.opens_at.slice(0, 2)), 24,
    ...events.map(event => Math.floor(clockMinutes(event.starts_at, space.timezone) / 60)))
  const hourMax = Math.max(Math.ceil((Number(space.closes_at.slice(0, 2)) * 60 + Number(space.closes_at.slice(3, 5))) / 60),
    ...events.map(event => Math.ceil(clockMinutes(event.ends_at, space.timezone) / 60)))
  const hours = Array.from({ length: hourMax - hourMin }, (_, index) => hourMin + index)
  const lessonsOn = (date: string) => events.filter(event => localDay(event.starts_at, space.timezone) === date)
  const ordered = lessonsOn(day)
  const nav = (delta: number) => setDay(plusDays(day, delta))
  return <div className="page-stack">
    <PageHeading title={t('calendar')} description={space.timezone}
      action={<Button variant="primary" onClick={() => newLesson(day)}><Plus size={18} />{t('addLesson')}</Button>} />
    {success && <Success>{t('saved')}</Success>}
    <div className="calendar-toolbar">
      <div className="calendar-navigation">
        <Button onClick={() => nav(-7)} aria-label={t('previousWeek')}><ChevronLeft size={19} /></Button>
        <Button onClick={() => setDay(today)}>{t('today')}</Button>
        <Button onClick={() => nav(7)} aria-label={t('nextWeek')}><ChevronRight size={19} /></Button>
      </div>
      <strong>{dayText(first, locale)} – {dayText(last, locale)}</strong>
      <Field label={t('lessonDay')}><input type="date" min="1900-01-01" max="9998-12-20" value={day}
        onChange={event => { if (event.target.validity.valid && event.target.value) setDay(event.target.value) }} /></Field>
    </div>
    <QueryState pending={choices.isPending} error={choices.error} retry={() => void choices.refetch()}>
      <div className="learning-filters">
        {space.kind === 'SCHOOL' && space.role !== 'ADMIN' && <Field label={t('calendarView')}>
          <select value={String(shared)} onChange={event => { setShared(event.target.value === 'true'); setTeacher('') }}>
            <option value="false">{t('myCalendar')}</option><option value="true">{t('schoolCalendar')}</option>
          </select>
        </Field>}
        {(space.role === 'ADMIN' || shared) && <Field label={t('teacher')}><select value={teacher} onChange={event => setTeacher(event.target.value)}>
          <option value="">{t('all')}</option>{choices.data?.teachers.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></Field>}
        {space.kind === 'SCHOOL' && <Field label={t('branch')}><select value={branch} onChange={event => { setBranch(event.target.value); setRoom('') }}>
          <option value="">{t('all')}</option>{choices.data?.branches.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></Field>}
        <Field label={t('room')}><select value={room} onChange={event => setRoom(event.target.value)}>
          <option value="">{t('all')}</option>{choices.data?.rooms.filter(item => !branch || item.branch_id === branch)
            .map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
        </select></Field>
      </div>
    </QueryState>
    <QueryState pending={query.isPending} error={query.error} retry={() => void query.refetch()}>
      <section className="calendar-week" aria-label={t('weeklyCalendar')} style={{ '--hours': hours.length } as CSSProperties}>
        <div className="calendar-scale" aria-hidden="true"><div className="calendar-top" />
          {hours.map(hour => <div key={hour}>{clockLabel(hour * 60)}</div>)}
        </div>
        {days.map(date => {
          const lanes: number[] = []
          const positioned = lessonsOn(date).map(event => {
            const begin = clockMinutes(event.starts_at, space.timezone)
            const end = Math.max(clockMinutes(event.ends_at, space.timezone), begin + 40)
            const free = lanes.findIndex(limit => limit <= begin)
            const lane = free === -1 ? lanes.length : free
            lanes[lane] = end
            return { event, begin, end, lane }
          })
          return <div key={date} className="calendar-day">
            <div className={'calendar-top' + (today === date ? ' calendar-today' : '')}>{dayText(date, locale, { weekday: 'short', day: 'numeric', month: 'short' })}</div>
            <div className="calendar-hours">
              {hours.map(hour => <button key={hour} type="button" className="calendar-slot" onClick={() => newLesson(date, clockLabel(hour * 60))}
                aria-label={t('addLessonAt', { date: dayText(date, locale), time: clockLabel(hour * 60) })}><Plus size={15} aria-hidden="true" /></button>)}
              {positioned.map(({ event, begin, end, lane }) => <div key={event.id} className="calendar-position" style={{
                top: (begin - hourMin * 60) / (hours.length * 60) * 100 + '%',
                height: (end - begin) / (hours.length * 60) * 100 + '%',
                width: 100 / lanes.length + '%', left: lane * 100 / lanes.length + '%',
              }}><EventCard event={event} zone={space.timezone} open={() => openEvent(event)} compact /></div>)}
            </div>
          </div>
        })}
      </section>
      <section className="calendar-agenda" aria-label={t('dailyAgenda')}>
        <div className="learning-tabs agenda-days">{days.map(date => <Button key={date} variant="ghost"
          aria-pressed={day === date} onClick={() => setDay(date)}>{dayText(date, locale, { weekday: 'short', day: 'numeric' })}</Button>)}</div>
        {ordered.length ? ordered.map(event => <EventCard key={event.id} event={event} zone={space.timezone} open={() => openEvent(event)} />)
          : <Empty message={t('noLessonsDay')} />}
      </section>
    </QueryState>
    {params.has('new') && choices.data && <LessonEditor space={space} choices={choices.data} day={day} hour={draftHour} close={close} saved={saved} />}
    {selected && choices.data && <EventDetail key={selected} id={selected} space={space} choices={choices.data} close={close} saved={saved} />}
    {publicEvent && <Modal title={t('sharedLesson')} onClose={() => setPublicEvent(null)}>
      <EventInfo event={publicEvent} zone={space.timezone} />
    </Modal>}
  </div>
}

function EventCard({ event, zone, open, compact = false }: {
  event: EventSummary; zone: string; open: () => void; compact?: boolean
}) {
  return <button type="button" className={[
    'calendar-event', event.editable ? 'calendar-own' : 'calendar-shared',
    event.conflicts.length ? 'calendar-conflict' : '', event.status === 'CANCELLED' ? 'calendar-cancelled' : '',
  ].join(' ')} onClick={open} title={compact ? event.title : undefined}>
    <EventInfo event={event} zone={zone} compact={compact} />
  </button>
}

function EventDetail({ id, space, choices, close, saved }: {
  id: string; space: WorkspaceOption; choices: Choices; close: () => void; saved: (lesson: Lesson) => void
}) {
  const { t, locale } = useLanguage()
  const [mode, setMode] = useState<'details' | 'edit' | 'journal' | 'cancel' | 'delete'>('details')
  const [scope, setScope] = useState<'one' | 'future'>('one')
  const path = learningPath(space) + '/lessons/' + id
  const query = useQuery({ queryKey: [...learningKey(space), 'lesson', id], queryFn: ({ signal }) => api<Lesson>(path, { signal }) })
  const cancel = useSave(space, () => api<Lesson>(path + '/cancel?scope=' + scope, { method: 'POST' }), saved)
  const remove = useSave(space, () => api(path, { method: 'DELETE' }), close)
  const event = query.data
  if (event && mode === 'edit') return <LessonEditor event={event} space={space} choices={choices} day={event.day} close={() => setMode('details')} saved={saved} />
  if (event && mode === 'journal') return <LessonJournal event={event} space={space} close={() => setMode('details')} />
  const canEdit = event?.status === 'PLANNED'
  return <Modal title={event?.title ?? t('calendar')} onClose={close} busy={cancel.isPending || remove.isPending}>
    <QueryState pending={query.isPending} error={query.error} retry={() => void query.refetch()}>
      {event && <div className="form-stack">
        <div className="learning-tabs"><span className="status">{t(event.status)}</span><span>{dayText(event.day, locale)} · {event.start_time}–{event.end_time}</span></div>
        <dl className="detail-list">
          <div><dt>{t('lessonMode')}</dt><dd>{t(event.mode)}</dd></div>
          {event.room_id && <div><dt>{t('room')}</dt><dd>{choices.rooms.find(item => item.id === event.room_id)?.name}</dd></div>}
          {event.online_url && <div><dt>{t('onlineLink')}</dt><dd><a href={event.online_url} target="_blank" rel="noreferrer">{event.online_url}</a></dd></div>}
          {event.description && <div><dt>{t('lessonDescription')}</dt><dd>{event.description}</dd></div>}
          {event.series_id && <div><dt>{t('repeatLesson')}</dt><dd>{t('weekly')}</dd></div>}
          {event.original_starts_at && <div><dt>{t('originalTime')}</dt><dd>{dayText(localDay(event.original_starts_at, space.timezone), locale)} · {timeText(event.original_starts_at, space.timezone, locale)}</dd></div>}
        </dl>
        {mode === 'details' && <div className="form-actions">
          {(event.status === 'PLANNED' || event.status === 'COMPLETED') && <Button variant="primary" onClick={() => setMode('journal')}>{t('journal')}</Button>}
          {canEdit && <><Button onClick={() => setMode('edit')}>{t('edit')}</Button>
            <Button onClick={() => setMode('cancel')}>{t('cancelLesson')}</Button>
            {!event.series_id && !event.original_starts_at && Date.parse(event.starts_at) > Date.now() &&
              <Button onClick={() => setMode('delete')}>{t('deleteLesson')}</Button>}</>}
        </div>}
        {mode === 'cancel' && <form className="form-stack" onSubmit={submit => { submit.preventDefault(); cancel.mutate() }}>
          <ErrorNote error={cancel.error} /><p>{t('cancelLessonPrompt')}</p>
          {event.series_id && <Field label={t('changeScope')}><select value={scope} onChange={change => setScope(change.target.value as typeof scope)}>
            <option value="one">{t('thisLesson')}</option><option value="future">{t('thisAndFuture')}</option>
          </select></Field>}
          <div className="form-actions"><Button disabled={cancel.isPending} onClick={() => setMode('details')}>{t('back')}</Button>
            <Button variant="primary" disabled={cancel.isPending} type="submit">{t('cancelLesson')}</Button></div>
        </form>}
        {mode === 'delete' && <><p>{t('deleteLessonPrompt')}</p><ErrorNote error={remove.error} /><div className="form-actions">
          <Button disabled={remove.isPending} onClick={() => setMode('details')}>{t('back')}</Button>
          <Button variant="primary" disabled={remove.isPending} onClick={() => remove.mutate()}>{t('deleteLesson')}</Button>
        </div></>}
      </div>}
    </QueryState>
  </Modal>
}
