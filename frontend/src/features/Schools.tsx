
import { useState } from 'react'
import { ArrowUpRight, School as SchoolIcon } from 'lucide-react'
import { useNavigate } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api, type Workspace } from '../api/client'
import { nameInput } from '../components/forms'
import { Button, Field, PageHeading, Status, type Column } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { useWorkspace } from '../layouts/AppLayout'
import { AddButton, ArchiveDialog, Directory, RecordForm, RowActions, Saved, useDirectory } from './Directory'

const schoolSchema = z.object({
  name: nameInput,
  timezone: z.string().trim().min(1, 'invalid_timezone').max(80, 'invalid_timezone'),
  opens_at: z.string().regex(/^\d{2}:\d{2}$/, 'invalid_time'),
  closes_at: z.string().regex(/^\d{2}:\d{2}$/, 'invalid_time'),
}).refine(data => data.opens_at < data.closes_at, { path: ['closes_at'], message: 'hours_order' })
type SchoolFields = z.infer<typeof schoolSchema>

function SchoolForm({ school, close, finish }: { school: Workspace | null; close: () => void; finish: () => void }) {
  const { t } = useLanguage()
  const form = useForm<SchoolFields>({
    resolver: zodResolver(schoolSchema),
    defaultValues: {
      name: school?.name ?? '', timezone: school?.timezone ?? 'Europe/Kyiv',
      opens_at: school?.opens_at.slice(0, 5) ?? '08:00', closes_at: school?.closes_at.slice(0, 5) ?? '20:00',
    },
  })
  const { register, formState: { errors } } = form
  return <RecordForm title={t(school ? 'editSchool' : 'addSchool')} form={form} onClose={close} onSaved={finish}
    action={body => api(school ? `/workspaces/${school.id}/school` : '/schools', { method: school ? 'PUT' : 'POST', body })}>
    <Field label={t('schoolName')} error={errors.name?.message}>
      <input {...register('name')} required maxLength={120} aria-invalid={!!errors.name} />
    </Field>
    <Field label={t('timezone')} error={errors.timezone?.message}>
      <input {...register('timezone')} required maxLength={80} aria-invalid={!!errors.timezone} />
    </Field>
    <div className="form-row">
      <Field label={t('opensAt')} error={errors.opens_at?.message}><input {...register('opens_at')} type="time" required aria-invalid={!!errors.opens_at} /></Field>
      <Field label={t('closesAt')} error={errors.closes_at?.message}><input {...register('closes_at')} type="time" required aria-invalid={!!errors.closes_at} /></Field>
    </div>
  </RecordForm>
}

export function Schools() {
  const { t } = useLanguage()
  const { selectWorkspace } = useWorkspace()
  const navigate = useNavigate()
  const source = useDirectory<Workspace>('/schools')
  const [editor, edit] = useState<Workspace | null | undefined>(undefined)
  const [archived, archive] = useState<Workspace | null>(null)
  const [saved, setSaved] = useState(false)
  const close = () => { edit(undefined); archive(null) }
  const finish = () => { close(); setSaved(true) }
  const add = () => { setSaved(false); edit(null) }
  const columns: Column<Workspace>[] = [
    { header: t('school'), render: school => <div className="table-name">
      <span className="icon-tile"><SchoolIcon size={19} aria-hidden="true" /></span>
      <div><strong>{school.name}</strong><small>{school.timezone}</small></div>
    </div> },
    { header: t('hours'), render: school => <span className="business-hours">{school.opens_at.slice(0, 5)}–{school.closes_at.slice(0, 5)}</span> },
    { header: t('status'), render: school => <Status active={school.active} /> },
    { header: t('actions'), actions: true, render: school => school.active && <RowActions
      edit={() => { setSaved(false); edit(school) }} archive={() => { setSaved(false); archive(school) }}>
      <Button variant="ghost" className="icon-button" aria-label={t('openSchool')} title={t('openSchool')} onClick={() => {
        selectWorkspace(school.id)
        navigate('/branches')
      }}><ArrowUpRight size={19} /></Button>
    </RowActions> },
  ]
  const action = <AddButton label={t('addSchool')} onClick={add} />
  return <div className="page-stack">
    <PageHeading title={t('schools')} description={t('schoolsIntro')} action={action} />
    <Saved show={saved} />
    <Directory source={source} columns={columns} label={t('schools')} empty={t('noSchools')} />
    {editor !== undefined && <SchoolForm school={editor} close={close} finish={finish} />}
    {archived && <ArchiveDialog name={archived.name} title={t('archiveSchool')}
      path={`/workspaces/${archived.id}/school/archive`} onClose={close} onSaved={finish} />}
  </div>
}
