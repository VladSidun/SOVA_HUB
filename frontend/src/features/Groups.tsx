import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import { Plus } from 'lucide-react'
import { api, getChoices, getPage, pageSize, type WorkspaceOption } from '../api/client'
import type { TariffInput } from '../api/finance'
import { levels, type BillingMode, type Choices, type Format, type Placement, type Student, type Unit } from '../api/learning'
import { Button, Empty, ErrorNote, Field, Modal, PageHeading, Pager, Status, Success, Table } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { formatName, FormActions, learningKey, learningPath, localDay, PlacementFields, QueryState, studentName, useChoices, useFormats, useSave, WorkspacePage } from './LearningShared'
import { CurrentRate, TariffFields, TariffHistory } from './Tariffs'

type View = 'all' | 'pair' | 'group' | 'formats'
type FormatForm = Pick<Format, 'name' | 'capacity' | 'billing_mode' | 'active'>
type UnitForm = Pick<Unit, 'name' | 'format_id' | 'level' | 'active' | 'teacher_id' | 'branch_id'>

export function Groups() {
  return <WorkspacePage>{space => <GroupDirectory key={space.id} space={space} />}</WorkspacePage>
}

function GroupDirectory({ space }: { space: WorkspaceOption }) {
  const { t } = useLanguage()
  const [params] = useSearchParams()
  const [view, setView] = useState<View>(params.get('view') === 'formats' ? 'formats' : 'all')
  const [state, setState] = useState('active')
  const [name, setName] = useState('')
  const [teacher, setTeacher] = useState(params.get('teacher_id') ?? '')
  const [branch, setBranch] = useState('')
  const [format, setFormat] = useState('')
  const [page, setPage] = useState(0)
  const [editFormat, setEditFormat] = useState<Format | 'new' | null>(null)
  const [editUnit, setEditUnit] = useState<Unit | 'new' | null>(null)
  const [members, setMembers] = useState<Unit | null>(null)
  const [saved, setSaved] = useState(false)
  const canManageFormats = space.role === 'ADMIN' || space.kind === 'PERSONAL'
  const choices = useChoices(space)
  const formats = useFormats(space)
  const filter = new URLSearchParams({ q: name, kind: view, state })
  if (teacher) filter.set('teacher_id', teacher)
  if (branch) filter.set('branch_id', branch)
  if (format) filter.set('format_id', format)
  const units = useQuery({
    queryKey: [...learningKey(space), 'units', filter.toString(), page],
    queryFn: ({ signal }) => getPage<Unit>(learningPath(space) + '/units?' + filter, page * pageSize, pageSize, signal),
    enabled: view !== 'formats',
  })
  const hide = () => { setEditFormat(null); setEditUnit(null) }
  const done = () => { hide(); setSaved(true) }
  return <div className="page-stack">
    <PageHeading title={t('groupsFormats')} action={view === 'formats' && !canManageFormats ? undefined :
      <Button variant="primary" onClick={() => view === 'formats' ? setEditFormat('new') : setEditUnit('new')}>
        <Plus size={18} />{t(view === 'formats' ? 'addFormat' : 'addUnit')}
      </Button>} />
    <div className="learning-tabs">{(['all', 'pair', 'group', 'formats'] as const).map(key =>
      <Button key={key} variant="ghost" aria-pressed={key === view} onClick={() => { setView(key); setPage(0) }}>{t(key)}</Button>)}</div>
    {saved && <Success>{t('saved')}</Success>}
    <QueryState pending={formats.isPending || choices.isPending} error={formats.error ?? choices.error}
      retry={() => { void choices.refetch(); void formats.refetch() }}>
      {view === 'formats' && <Table label={t('formats')} records={formats.data ?? []} columns={[
        { header: t('name'), render: item => formatName(item, t) },
        { header: t('capacity'), render: item => item.capacity },
        { header: t('currentTariff'), render: item => <CurrentRate space={space} format={item} /> },
        { header: t('status'), render: item => <Status active={item.active} /> },
        ...(canManageFormats ? [{ header: t('actions'), actions: true,
          render: (item: Format) => <Button onClick={() => setEditFormat(item)}>{t('edit')}</Button> }] : []),
      ]} />}
      {view !== 'formats' && <>
        <div className="learning-filters">
          <Field label={t('searchName')}><input type="search" maxLength={200} value={name} onChange={event => { setName(event.target.value); setPage(0) }} /></Field>
          <Field label={t('status')}><select value={state} onChange={event => { setState(event.target.value); setPage(0) }}>
            {['active', 'archived', 'all'].map(key => <option value={key} key={key}>{t(key)}</option>)}
          </select></Field>
          <Field label={t('format_id')}><select value={format} onChange={event => { setFormat(event.target.value); setPage(0) }}>
            <option value="">{t('all')}</option>{formats.data?.filter(item => item.capacity > 1).map(item =>
              <option key={item.id} value={item.id}>{formatName(item, t)}</option>)}
          </select></Field>
          {space.role === 'ADMIN' && <Field label={t('teacher')}><select value={teacher} onChange={event => { setTeacher(event.target.value); setPage(0) }}>
            <option value="">{t('all')}</option>{choices.data?.teachers.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></Field>}
          {space.kind === 'SCHOOL' && <Field label={t('branch')}><select value={branch} onChange={event => { setBranch(event.target.value); setPage(0) }}>
            <option value="">{t('all')}</option>{choices.data?.branches.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></Field>}
        </div>
        <QueryState pending={units.isPending} error={units.error} retry={() => void units.refetch()}>
          {units.data?.items.length ? <Table label={t('groupsFormats')} records={units.data.items} columns={[
            { header: t('name'), render: item => <Button variant="ghost" className="text-action" onClick={() => setMembers(item)}>{item.name}</Button> },
            { header: t('grouping'), render: item => t(item.capacity === 2 ? 'pair' : 'group') },
            { header: t('format_id'), render: item => formatName(formats.data?.find(format => format.id === item.format_id), t) },
            { header: t('members'), render: item => item.member_count + ' / ' + item.capacity },
            { header: t('level'), render: item => item.level ?? '—' },
            { header: t('status'), render: item => <Status active={item.active} /> },
            { header: t('actions'), actions: true, render: item => <Button onClick={() => setEditUnit(item)}>{t('edit')}</Button> },
          ]} /> : <Empty message={t('noUnits')} />}
          <Pager index={page} more={units.data?.has_more ?? false} move={setPage} />
        </QueryState>
      </>}
    </QueryState>
    {editFormat && <FormatEditor space={space} record={editFormat === 'new' ? undefined : editFormat} close={hide} done={done} />}
    {editUnit && choices.data && formats.data && <UnitEditor space={space} choices={choices.data} formats={formats.data}
      record={editUnit === 'new' ? undefined : editUnit} close={hide} done={done} />}
    {members && <Members space={space} unit={members} close={() => setMembers(null)} />}
  </div>
}

function FormatEditor({ space, record, close, done }: { space: WorkspaceOption; record?: Format; close: () => void; done: () => void }) {
  const { t } = useLanguage()
  const [data, setData] = useState<FormatForm>(record ? {
    name: record.name, capacity: record.capacity, billing_mode: record.billing_mode, active: record.active,
  } : { name: '', capacity: 2, billing_mode: 'MONTHLY', active: true })
  const today = localDay(new Date(), space.timezone)
  const [rate, setRate] = useState('')
  const [effective, setEffective] = useState(data.billing_mode === 'MONTHLY' ? today.slice(0, 7) + '-01' : today)
  const save = useSave(space, (body: FormatForm & { tariff?: TariffInput }) => api(learningPath(space) + '/formats' + (record ? '/' + record.id : ''),
    { method: record ? 'PUT' : 'POST', body }), done)
  return <Modal title={t(record ? 'editFormat' : 'addFormat')} onClose={close} busy={save.isPending}>
    <form className="form-stack" onSubmit={event => {
      event.preventDefault()
      save.mutate({
        ...data,
        billing_mode: record && rate ? record.billing_mode : data.billing_mode,
        name: data.name.trim(),
        tariff: rate ? { billing_mode: data.billing_mode, rate, effective_from: effective } : undefined,
      })
    }}>
      <ErrorNote error={save.error} />
      <Field label={t('name')}><input required maxLength={120} value={data.name} onChange={event => setData({ ...data, name: event.target.value })} /></Field>
      <Field label={t('capacity')}><input required type="number" min={record?.preset === 'GROUP' ? 3 : 1} max={8}
        readOnly={record?.preset === 'INDIVIDUAL' || record?.preset === 'PAIR'}
        value={data.capacity || ''} onChange={event => setData({ ...data, capacity: Number(event.target.value) })} /></Field>
      <Field label={t('billing_mode')}><select value={data.billing_mode} onChange={event => {
        const mode = event.target.value as BillingMode
        setData({ ...data, billing_mode: mode })
        setEffective(mode === 'MONTHLY' ? today.slice(0, 7) + '-01' : today)
      }}>
        <option value="MONTHLY">{t('MONTHLY')}</option><option value="PER_LESSON">{t('PER_LESSON')}</option></select></Field>
      <TariffFields value={{ billing_mode: data.billing_mode, rate, effective_from: effective }} optional
        onChange={value => { setRate(value.rate); setEffective(value.effective_from) }} />
      {record && <label className="check-field"><input type="checkbox" checked={data.active} onChange={event => setData({ ...data, active: event.target.checked })} />{t('active')}</label>}
      <FormActions close={close} busy={save.isPending} />
    </form>
    {record && <TariffHistory space={space} format={record} />}
  </Modal>
}

function UnitEditor({ space, choices, formats, record, close, done }: {
  space: WorkspaceOption; choices: Choices; formats: Format[]; record?: Unit; close: () => void; done: () => void
}) {
  const { t } = useLanguage()
  const [data, setData] = useState<UnitForm>(record ? {
    name: record.name, format_id: record.format_id, level: record.level, active: record.active,
    teacher_id: record.teacher_id, branch_id: record.branch_id,
  } : { name: '', format_id: '', level: null, active: true, teacher_id: null, branch_id: null })
  const save = useSave(space, (body: UnitForm) => api(learningPath(space) + '/units' + (record ? '/' + record.id : ''),
    { method: record ? 'PUT' : 'POST', body }), done)
  return <Modal title={t(record ? 'editUnit' : 'addUnit')} onClose={close} busy={save.isPending}>
    <form className="form-stack" onSubmit={event => { event.preventDefault(); save.mutate({ ...data, name: data.name.trim() }) }}>
      <ErrorNote error={save.error} />
      <Field label={t('name')}><input required maxLength={120} value={data.name} onChange={event => setData({ ...data, name: event.target.value })} /></Field>
      <div className="learning-form">
        <Field label={t('format_id')}><select required value={data.format_id} onChange={event => setData({ ...data, format_id: event.target.value })}>
          <option value="">{t('selectFormat')}</option>
          {formats.filter(format => (format.active && format.capacity > 1) || format.id === data.format_id).map(format =>
            <option value={format.id} key={format.id}>{formatName(format, t)} · {format.capacity}</option>)}
        </select></Field>
        <Field label={t('level')}><select value={data.level ?? ''} onChange={event => setData({ ...data, level: event.target.value || null })}>
          <option value="">{t('undefinedLevel')}</option>{levels.map(level => <option key={level}>{level}</option>)}
        </select></Field>
        <PlacementFields space={space} choices={choices} value={data} onChange={(value: Placement) => setData({ ...data, ...value })} />
      </div>
      {record && <label className="check-field"><input type="checkbox" checked={data.active}
        onChange={event => setData({ ...data, active: event.target.checked })} />{t('active')}</label>}
      {record?.active && !data.active && <p className="notice learning-warning">{t('archiveUnitHint')}</p>}
      <FormActions close={close} busy={save.isPending} />
    </form>
  </Modal>
}

function Members({ space, unit, close }: { space: WorkspaceOption; unit: Unit; close: () => void }) {
  const { t } = useLanguage()
  const [selection, setSelection] = useState('')
  const [changed, setChanged] = useState(false)
  const path = learningPath(space)
  const roster = useQuery({ queryKey: [...learningKey(space), 'members', unit.id],
    queryFn: ({ signal }) => api<Student[]>(path + '/units/' + unit.id + '/members', { signal }) })
  const conditions = new URLSearchParams({ status: 'ACTIVE', teacher_id: unit.teacher_id ?? '' })
  if (unit.branch_id) conditions.set('branch_id', unit.branch_id)
  const choices = useQuery({ queryKey: [...learningKey(space), 'memberChoices', unit.id],
    queryFn: ({ signal }) => getChoices<Student>(path + '/students?' + conditions, signal), enabled: unit.active })
  const mutation = useSave(space, (value: { student_id: string; unit_id: string | null }) =>
    api(path + '/students/' + value.student_id + '/enrollment', { method: 'PUT', body: { unit_id: value.unit_id } }),
  () => { setSelection(''); setChanged(true) })
  const available = choices.data?.filter(item => item.unit_id !== unit.id && !roster.data?.some(row => row.id === item.id))
  return <Modal title={unit.name} onClose={close} busy={mutation.isPending}>
    <div className="form-stack">
      {changed && <Success>{t('saved')}</Success>}
      <ErrorNote error={mutation.error} />
      <QueryState pending={roster.isPending} error={roster.error} retry={() => void roster.refetch()}>
        <h3>{t('members')} · {roster.data?.length ?? 0} / {unit.capacity}</h3>
        {roster.data?.length ? <ul className="record-list">{roster.data.map(student => <li className="record-line" key={student.id}>
          <strong>{studentName(student)}</strong><Button disabled={mutation.isPending}
            onClick={() => mutation.mutate({ student_id: student.id, unit_id: null })}>{t('removeMember')}</Button>
        </li>)}</ul> : <Empty message={t('noMembers')} />}
      </QueryState>
      {unit.active && <QueryState pending={choices.isPending} error={choices.error} retry={() => void choices.refetch()}>
        <form className="form-stack" onSubmit={event => { event.preventDefault(); mutation.mutate({ student_id: selection, unit_id: unit.id }) }}>
          <Field label={t('addOrMoveMember')} hint={t('assignmentHint')}>
            <select required value={selection} onChange={event => setSelection(event.target.value)}>
              <option value="">{t('selectStudent')}</option>
              {available?.map(student => <option key={student.id} value={student.id}>{studentName(student)}</option>)}
            </select>
          </Field>
          <Button variant="primary" type="submit" disabled={!selection || mutation.isPending}>{t('addOrMoveMember')}</Button>
        </form>
      </QueryState>}
    </div>
  </Modal>
}
