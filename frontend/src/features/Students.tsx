import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { StudentPayments } from './Payments'
import { Plus } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api, getPage, pageSize, type WorkspaceOption } from '../api/client'
import { levels, type AttendanceHistory, type Choices, type Format, type History, type Student, type StudentInput, type StudentNote, type StudentStatus, type Unit } from '../api/learning'
import { applyFormError, emailInput, nameInput } from '../components/forms'
import { Button, Empty, ErrorNote, Field, Modal, PageHeading, Pager, Success, Table } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { dayText, formatName, FormActions, learningKey, learningPath, localDay, PlacementFields, QueryState, statuses, studentName, useChoices, useFormats, useSave, useUnits, WorkspacePage } from './LearningShared'

const filters = {
  q: '', status: 'CURRENT', level: '', grouping: 'all', format_id: '', unit_id: '',
  teacher_id: '', branch_id: '', age: '', sort: 'name', descending: 'false',
}

const textFields = ['last_name', 'first_name', 'middle_name', 'grade', 'education', 'city'] as const

export function Students() {
  return <WorkspacePage>{space => <StudentDirectory key={space.id} space={space} />}</WorkspacePage>
}

function StudentDirectory({ space }: { space: WorkspaceOption }) {
  const { t } = useLanguage()
  const [params, setParams] = useSearchParams()
  const [filter, setFilter] = useState(filters)
  const [page, setPage] = useState(0)
  const [message, setMessage] = useState('')
  const choiceQuery = useChoices(space)
  const formatQuery = useFormats(space)
  const unitQuery = useUnits(space, '?state=all')
  const formats = formatQuery.data ?? []
  const units = unitQuery.data ?? []
  const choices = choiceQuery.data
  const queryParams = new URLSearchParams(Object.entries(filter).filter(([key, value]) => key !== 'age' && !!value))
  if (filter.age) {
    const [min = '0', max] = filter.age.split('-')
    queryParams.set('min_age', min)
    if (max) queryParams.set('max_age', max)
  }
  const path = learningPath(space) + '/students'
  const list = useQuery({
    queryKey: [...learningKey(space), 'students', queryParams.toString(), page],
    queryFn: ({ signal }) => getPage<Student>(path + '?' + queryParams, page * pageSize, pageSize, signal),
  })
  function change(key: keyof typeof filters, value: string) {
    setPage(0)
    setFilter(previous => ({ ...previous, [key]: value }))
  }
  const show = (id: string) => setParams({ student: id })
  const close = () => setParams({})
  const select = (key: keyof typeof filters, values: { id: string; name: string }[], emptyLabel = t('all')) =>
    <Field label={t(key === 'descending' ? 'sortDirection' : key)}>
      <select value={filter[key]} onChange={event => change(key, event.target.value)}>
        {!values.some(item => item.id === '') && <option value="">{emptyLabel}</option>}
        {values.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
      </select>
    </Field>
  const translations = (keys: string[]) => keys.map(id => ({ id, name: t(id) }))
  return <div className="page-stack">
    <PageHeading title={t('students')} action={<Button variant="primary" onClick={() => show('new')}><Plus size={18} />{t('addStudent')}</Button>} />
    {message === 'saved' || message === 'deletedStudent' ? <Success>{t(message)}</Success> : message && <div className="notice learning-warning" role="status">{t(message)}</div>}
    <div className="learning-filters">
      <Field label={t('searchName')}><input type="search" value={filter.q} maxLength={200} onChange={event => change('q', event.target.value)} /></Field>
      {select('status', translations(['CURRENT', 'ACTIVE', 'PAUSED', 'ARCHIVED', 'ALL']))}
      {select('grouping', translations(['all', 'grouped', 'individual']))}
      {select('format_id', formats.map(item => ({ id: item.id, name: formatName(item, t) })))}
      {select('unit_id', units.map(unit => ({ id: unit.id, name: unit.name })))}
      {select('level', levels.map(id => ({ id, name: id })))}
      {select('age', [{ id: '0-17', name: t('under18') }, { id: '18-24', name: '18–24' }, { id: '25-39', name: '25–39' }, { id: '40', name: '40+' }])}
      {space.role === 'ADMIN' && select('teacher_id', choices?.teachers ?? [])}
      {space.kind === 'SCHOOL' && select('branch_id', choices?.branches ?? [])}
      {select('sort', translations(['name', 'age', 'level', 'created']))}
      {select('descending', [{ id: 'false', name: t('ascending') }, { id: 'true', name: t('descending') }])}
    </div>
    <QueryState pending={list.isPending || choiceQuery.isPending || formatQuery.isPending || unitQuery.isPending}
      error={list.error ?? choiceQuery.error ?? formatQuery.error ?? unitQuery.error}
      retry={() => { void list.refetch(); void choiceQuery.refetch(); void formatQuery.refetch(); void unitQuery.refetch() }}>
      {list.data?.items.length ? <Table label={t('students')} records={list.data.items} columns={[
        { header: t('fullName'), render: student => <Button className="text-action" variant="ghost" onClick={() => show(student.id)}>{studentName(student)}</Button> },
        { header: t('age'), render: student => student.age },
        { header: t('level'), render: student => student.level ?? '—' },
        { header: t('format_id'), render: student => formatName(formats.find(item => item.id === student.format_id), t) },
        { header: t('unit_id'), render: student => units.find(unit => unit.id === student.unit_id)?.name ?? '—' },
        { header: t('status'), render: student => <span className={'status ' + (student.status === 'ACTIVE' ? 'status-active' : '')}>{t(student.status)}</span> },
      ]} /> : <Empty message={t('noStudents')} />}
      <Pager index={page} more={list.data?.has_more ?? false} move={setPage} />
    </QueryState>
    {choices && params.get('student') === 'new' && <StudentEditor space={space} choices={choices} close={close}
      saved={student => { setMessage(student.contact_warning ? 'contactMatch' : 'saved'); show(student.id) }} />}
    {choices && params.get('student') && params.get('student') !== 'new' &&
      <StudentCard key={params.get('student')} id={params.get('student')!} space={space} choices={choices} formats={formats} units={units}
        close={close} deleted={() => { close(); setMessage('deletedStudent') }} />}
    {choices && params.get('student') === 'new' && choiceQuery.error && <ErrorNote error={choiceQuery.error} />}
  </div>
}

const phoneInput = z.string().trim().refine(value => !value || /^\+?[0-9]{7,15}$/.test(value.replace(/[ .()-]/g, '')), 'invalid_phone')
const studentFields = z.object({
  first_name: nameInput, last_name: nameInput, middle_name: z.string().max(120),
  education: z.string().max(120), grade: z.string().max(120), city: z.string().max(120),
  profile_notes: z.string().max(4000), email: z.union([emailInput, z.literal('')]),
  phone: phoneInput, guardian_phone: phoneInput, level: z.string(), birth_date: z.iso.date('invalid_value'),
  teacher_id: z.string().nullable(), branch_id: z.string().nullable(), status: z.enum(statuses),
})
type StudentFields = z.infer<typeof studentFields>

function StudentEditor({ space, choices, student, close, saved }: {
  space: WorkspaceOption; choices: Choices; student?: Student; close: () => void; saved: (student: Student) => void
}) {
  const { t } = useLanguage()
  const today = localDay(new Date(), space.timezone)
  const schema = studentFields.superRefine((value, context) => {
    if (value.birth_date > today) context.addIssue({ code: 'custom', path: ['birth_date'], message: 'birth_in_future' })
    const year = Number(value.birth_date.slice(0, 4))
    const eighteenth = String(year + 18).padStart(4, '0') + value.birth_date.slice(4)
    if (eighteenth > today && !value.guardian_phone)
      context.addIssue({ code: 'custom', path: ['guardian_phone'], message: 'guardian_required' })
  })
  const form = useForm<StudentFields>({
    resolver: zodResolver(schema),
    defaultValues: {
      first_name: student?.first_name ?? '', last_name: student?.last_name ?? '', middle_name: student?.middle_name ?? '',
      birth_date: student?.birth_date ?? '', level: student?.level ?? '', education: student?.education ?? '',
      grade: student?.grade ?? '', city: student?.city ?? '', email: student?.email ?? '', phone: student?.phone ?? '',
      guardian_phone: student?.guardian_phone ?? '', profile_notes: student?.profile_notes ?? '',
      teacher_id: student?.teacher_id ?? null, branch_id: student?.branch_id ?? null, status: student?.status ?? 'ACTIVE',
    },
  })
  const mutation = useSave(space, (body: StudentInput) => api<Student>(learningPath(space) + '/students' + (student ? '/' + student.id : ''),
    { method: student ? 'PUT' : 'POST', body }), saved)
  const errors = form.formState.errors
  return <Modal title={t(student ? 'editStudent' : 'addStudent')} onClose={close} busy={mutation.isPending}>
    <form className="form-stack" onSubmit={form.handleSubmit(value => {
      mutation.mutate({ ...value, phone: value.phone || null, guardian_phone: value.guardian_phone || null,
        email: value.email || null, level: value.level || null }, { onError: error => applyFormError(error, form.setError) })
    })}>
      <ErrorNote error={mutation.error} />
      <div className="learning-form">
        {textFields.map(key => <Field label={t(key)} key={key} error={errors[key]?.message}><input maxLength={120} {...form.register(key)} /></Field>)}
        <Field label={t('birth_date')} error={errors.birth_date?.message}><input type="date" max={today} {...form.register('birth_date')} /></Field>
        <Field label={t('level')}><select {...form.register('level')}><option value="">{t('undefinedLevel')}</option>
          {levels.map(level => <option key={level}>{level}</option>)}</select></Field>
        {(['email', 'phone', 'guardian_phone'] as const).map(key => <Field key={key} label={t(key)} error={errors[key]?.message}
          hint={key === 'guardian_phone' ? t('guardianHint') : undefined}>
          <input type={key === 'email' ? 'email' : 'tel'} {...form.register(key)} />
        </Field>)}
        <Field label={t('status')}><select {...form.register('status')}>{statuses.map(status => <option key={status} value={status}>{t(status)}</option>)}</select></Field>
        <PlacementFields space={space} choices={choices}
          value={{ teacher_id: form.watch('teacher_id'), branch_id: form.watch('branch_id') }}
          errors={{ teacher_id: errors.teacher_id?.message, branch_id: errors.branch_id?.message }}
          onChange={value => { form.setValue('teacher_id', value.teacher_id); form.setValue('branch_id', value.branch_id) }} />
      </div>
      <Field label={t('profile_notes')}><textarea rows={3} {...form.register('profile_notes')} /></Field>
      <FormActions close={close} busy={mutation.isPending} />
    </form>
  </Modal>
}

function StudentCard({ id, space, choices, formats, units, close, deleted }: {
  id: string; space: WorkspaceOption; choices: Choices; formats: Format[]; units: Unit[]; close: () => void; deleted: () => void
}) {
  const { t, locale } = useLanguage()
  const [tab, setTab] = useState('overview')
  const [editing, setEditing] = useState(false)
  const [removing, setRemoving] = useState(false)
  const [message, setMessage] = useState('')
  const path = learningPath(space) + '/students/' + id
  const query = useQuery({ queryKey: [...learningKey(space), 'student', id], queryFn: ({ signal }) => api<Student>(path, { signal }) })
  const history = useQuery({ queryKey: [...learningKey(space), 'studentHistory', id], enabled: tab === 'overview',
    queryFn: ({ signal }) => api<History>(path + '/history', { signal }) })
  const attendance = useQuery({ queryKey: [...learningKey(space), 'studentAttendance', id], enabled: tab === 'attendance',
    queryFn: ({ signal }) => api<AttendanceHistory>(path + '/attendance', { signal }) })
  const notes = useQuery({ queryKey: [...learningKey(space), 'studentNotes', id], enabled: tab === 'notes',
    queryFn: ({ signal }) => api<StudentNote[]>(path + '/notes', { signal }) })
  const status = useSave(space, (next: StudentStatus) => api(path + '/status/' + next, { method: 'POST' }), () => setMessage('saved'))
  const remove = useSave(space, () => api(path, { method: 'DELETE' }), deleted)
  const assign = useSave(space, (value: string) => api(path + '/enrollment', { method: 'PUT',
    body: value.startsWith('f:') ? { format_id: value.slice(2) } : { unit_id: value || null } }), () => setMessage('saved'))
  const student = query.data
  if (editing && student) return <StudentEditor space={space} choices={choices} student={student} close={() => setEditing(false)}
    saved={result => { setEditing(false); setMessage(result.contact_warning ? 'contactMatch' : 'saved') }} />
  if (removing) return <Modal title={t('deleteStudent')} onClose={() => setRemoving(false)} busy={remove.isPending}>
    <p>{t('deleteStudentPrompt')}</p><ErrorNote error={remove.error} />
    <div className="form-actions"><Button onClick={() => setRemoving(false)}>{t('cancel')}</Button>
      <Button variant="primary" disabled={remove.isPending} onClick={() => remove.mutate()}>{t('deleteStudent')}</Button></div>
  </Modal>
  const detailDate = (value: string) => dayText(localDay(value, space.timezone), locale)
  return <Modal title={student ? studentName(student) : t('students')} onClose={close}>
    <QueryState pending={query.isPending} error={query.error} retry={() => void query.refetch()}>
      {student && <div className="form-stack">
        <div className="learning-tabs" aria-label={t('studentCard')}>{['overview', 'attendance', 'payments', 'notes'].map(key =>
          <Button key={key} aria-pressed={tab === key} variant="ghost" onClick={() => setTab(key)}>{t(key === 'notes' ? 'studentNotes' : key)}</Button>)}</div>
        {(message === 'contactMatch' || student.contact_warning) && <div className="notice learning-warning" role="status">{t('contactMatch')}</div>}
        {message === 'saved' && <Success>{t(message)}</Success>}
        <ErrorNote error={status.error ?? assign.error} />
        {tab === 'overview' && <>
          <dl className="detail-list">
            {([['birth_date', dayText(student.birth_date, locale)], ['age', student.age], ['status', t(student.status)],
              ['teacher', choices.teachers.find(item => item.id === student.teacher_id)?.name],
              ['branch', choices.branches.find(item => item.id === student.branch_id)?.name],
              ['level', student.level], ['grade', student.grade], ['education', student.education],
              ['email', student.email], ['phone', student.phone], ['guardian_phone', student.guardian_phone],
              ['city', student.city], ['profile_notes', student.profile_notes], ['created', detailDate(student.created_at)]] as const)
              .filter(([, value]) => !!value || value === 0).map(([key, value]) =>
                <div key={key}><dt>{t(key)}</dt><dd>{value}</dd></div>)}
          </dl>
          <Field label={t('assignment')} hint={t('assignmentHint')}>
            <select value={student.unit_id ?? (student.format_id ? 'f:' + student.format_id : '')} disabled={assign.isPending}
              onChange={event => assign.mutate(event.target.value)}>
              <option value="">{t('noAssignment')}</option>
              {formats.filter(format => (format.active && format.capacity === 1) || format.id === student.format_id && !student.unit_id)
                .map(format => <option key={format.id} value={'f:' + format.id} disabled={student.status !== 'ACTIVE'}>{formatName(format, t)}</option>)}
              {units.filter(unit => (unit.active && unit.teacher_id === student.teacher_id && unit.branch_id === student.branch_id) || unit.id === student.unit_id)
                .map(unit => <option key={unit.id} value={unit.id} disabled={student.status !== 'ACTIVE'}>{unit.name}</option>)}
            </select>
          </Field>
          <div className="form-actions">
            <Button onClick={() => setEditing(true)}>{t('edit')}</Button>
            <Button disabled={status.isPending} onClick={() => status.mutate(student.status === 'ARCHIVED' ? 'ACTIVE' : 'ARCHIVED')}>{t(student.status === 'ARCHIVED' ? 'restore' : 'archive')}</Button>
            <Button onClick={() => setRemoving(true)}>{t('deleteStudent')}</Button>
          </div>
          <QueryState pending={history.isPending} error={history.error} retry={() => void history.refetch()}>
            <h3>{t('statusHistory')}</h3>
            <ul className="record-list">{history.data?.statuses.map(item => <li key={item.id}>
              <strong>{t(item.status)}</strong><span>{detailDate(item.changed_at)} · {choices.teachers.find(teacher => teacher.id === item.teacher_id)?.name ?? '—'}</span>
            </li>)}</ul>
            <h3>{t('assignmentHistory')}</h3>
            {history.data?.enrollments.length ? <ul className="record-list">{history.data.enrollments.map(item => <li key={item.id}>
              <strong>{units.find(unit => unit.id === item.unit_id)?.name ?? formatName(formats.find(format => format.id === item.format_id), t)}</strong>
              <span>{dayText(item.starts_on, locale)} → {item.ends_on ? dayText(item.ends_on, locale) : t('CURRENT')}</span>
            </li>)}</ul> : <p>{t('noAssignment')}</p>}
          </QueryState>
        </>}
        {tab === 'attendance' && <QueryState pending={attendance.isPending} error={attendance.error} retry={() => void attendance.refetch()}>
          {attendance.data && <>
            <div className="learning-tabs"><strong>{attendance.data.rate === null ? t('noData') : new Intl.NumberFormat(locale, { style: 'percent', maximumFractionDigits: 1 }).format(attendance.data.rate / 100)}</strong>
              <span>{t('absenceStreak', { count: attendance.data.consecutive_absences })}</span></div>
            {attendance.data.items.length ? <ul className="record-list">{attendance.data.items.map(item =>
              <li key={item.id}><strong>{item.title}</strong><span>{detailDate(item.starts_at)} · {t(item.status)}</span>{item.topic && <p>{item.topic}</p>}</li>)}</ul> : <Empty message={t('noAttendance')} />}
          </>}
        </QueryState>}
        {tab === 'notes' && <QueryState pending={notes.isPending} error={notes.error} retry={() => void notes.refetch()}>
          {notes.data?.length ? <ul className="record-list">{notes.data.map(note => <li key={note.id}>
            <strong>{note.title}</strong><span>{detailDate(note.starts_at)}</span><p>{note.body}</p></li>)}</ul> : <Empty message={t('noNotes')} />}
        </QueryState>}
        {tab === 'payments' && <StudentPayments space={space} id={id} />}
      </div>}
    </QueryState>
  </Modal>
}
