
import { useState } from 'react'
import { DoorOpen, Network } from 'lucide-react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api, type Entry } from '../api/client'
import { nameInput } from '../components/forms'
import { Empty, ErrorNote, Field, Loading, PageHeading, Status, type Column } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { useWorkspace } from '../layouts/AppLayout'
import { AddButton, ArchiveDialog, Directory, RecordForm, RowActions, Saved, useBranches, useDirectory } from './Directory'

const names = {
  branches: { icon: Network, add: 'addBranch', edit: 'editBranch', archive: 'archiveBranch', empty: 'noBranches', intro: 'branchesIntro', field: 'branchName' },
  rooms: { icon: DoorOpen, add: 'addRoom', edit: 'editRoom', archive: 'archiveRoom', empty: 'noRooms', intro: 'roomsIntro', field: 'roomName' },
} as const
type LocationKind = keyof typeof names

const locationSchema = z.object({ name: nameInput, branch_id: z.string().uuid('branch_required').optional() })
type LocationFields = z.infer<typeof locationSchema>

function LocationForm({ item, kind, path, branch, branches, close, finish }: {
  item: Entry | null; kind: LocationKind; path: string; branch?: Entry; branches?: Entry[];
  close: () => void; finish: () => void
}) {
  const { t } = useLanguage()
  const form = useForm<LocationFields>({
    resolver: zodResolver(locationSchema),
    defaultValues: { name: item?.name ?? '', branch_id: branch?.id },
  })
  const { register, formState: { errors } } = form
  return <RecordForm title={t(names[kind][item ? 'edit' : 'add'])} form={form} onClose={close} onSaved={finish}
    action={body => api(item ? `${path}/${item.id}` : path, { method: item ? 'PUT' : 'POST', body })}>
    <Field label={t(names[kind].field)} error={errors.name?.message}>
      <input {...register('name')} required maxLength={120} aria-invalid={!!errors.name} />
    </Field>
    {branch && <Field label={t('branch')} error={errors.branch_id?.message}>
      <select {...register('branch_id')} required aria-invalid={!!errors.branch_id}>
        {branches?.filter(item => item.active).map(item => <option value={item.id} key={item.id}>{item.name}</option>)}
      </select>
    </Field>}
  </RecordForm>
}

function LocationList({ kind, workspaceId, branch, branches, toolbar }: {
  kind: LocationKind; workspaceId: string; branch?: Entry; branches?: Entry[]; toolbar?: React.ReactNode
}) {
  const { t } = useLanguage()
  const path = `/workspaces/${workspaceId}/${kind}`
  const source = useDirectory<Entry>(branch ? `${path}?branch_id=${branch.id}` : path)
  const [editor, edit] = useState<Entry | null | undefined>(undefined)
  const [archived, archive] = useState<Entry | null>(null)
  const [saved, setSaved] = useState(false)
  const close = () => { edit(undefined); archive(null) }
  const finish = () => { close(); setSaved(true) }
  const add = () => { setSaved(false); edit(null) }
  const { icon: Icon, ...labels } = names[kind]
  const editable = !branch || branch.active
  const columns: Column<Entry>[] = [
    { header: t('name'), render: item => <div className="table-name">
      <span className="icon-tile"><Icon size={19} aria-hidden="true" /></span><strong>{item.name}</strong>
    </div> },
    { header: t('status'), render: item => <Status active={item.active && editable} /> },
    { header: t('actions'), actions: true, render: item => editable && item.active && <RowActions
      edit={() => { setSaved(false); edit(item) }} archive={() => { setSaved(false); archive(item) }} /> },
  ]
  const action = editable ? <AddButton label={t(labels.add)} onClick={add} /> : undefined
  return <div className="page-stack">
    <PageHeading title={t(kind)} description={t(labels.intro)} action={action} />
    {toolbar}
    <Saved show={saved} />
    <Directory source={source} columns={columns} label={t(kind)} empty={t(labels.empty)} />
    {editor !== undefined && <LocationForm item={editor} kind={kind} path={path} branch={branch}
      branches={branches} close={close} finish={finish} />}
    {archived && <ArchiveDialog name={archived.name} title={t(labels.archive)}
      path={`${path}/${archived.id}/archive`} onClose={close} onSaved={finish} />}
  </div>
}

function SchoolRooms({ id }: { id: string }) {
  const { t } = useLanguage()
  const query = useBranches(`/workspaces/${id}/branches`)
  const [selected, select] = useState('')
  if (query.isPending) return <Loading />
  if (query.isError) return <ErrorNote error={query.error} retry={() => void query.refetch()} />
  const branch = query.data.find(item => item.id === selected) ?? query.data[0]
  if (!branch) return <Empty message={t('noBranches')} />
  const picker = <div className="filter-bar"><Field label={t('branch')}>
    <select value={branch.id} onChange={event => select(event.target.value)}>
      {query.data.map(item => <option key={item.id} value={item.id}>{item.name}{!item.active ? ` · ${t('archived')}` : ''}</option>)}
    </select>
  </Field></div>
  return <LocationList key={branch.id} kind="rooms" workspaceId={id} branch={branch} branches={query.data} toolbar={picker} />
}

export function Locations({ kind }: { kind: LocationKind }) {
  const { t } = useLanguage()
  const { workspace } = useWorkspace()
  if (!workspace) return <Empty message={t('noSchoolSelected')} />
  if (kind === 'rooms' && workspace.kind === 'SCHOOL') return <SchoolRooms key={workspace.id} id={workspace.id} />
  return <LocationList key={workspace.id + kind} workspaceId={workspace.id} kind={kind} />
}
