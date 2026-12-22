
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api, type Entry, type Teacher } from '../api/client'
import { emailInput } from '../components/forms'
import { Empty, ErrorNote, Field, Loading, PageHeading, Status, type Column } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { useWorkspace } from '../layouts/AppLayout'
import { AddButton, Directory, RecordForm, RowActions, Saved, useBranches, useDirectory } from './Directory'

const teacherSchema = z.object({
  email: emailInput,
  branch_ids: z.array(z.string().uuid()).max(100, 'invalid_value'),
  active: z.boolean(),
  job_title: z.string().trim().max(120, 'invalid_value'),
  notes: z.string().trim().max(1000, 'invalid_value'),
}).refine(values => !values.active || values.branch_ids.length > 0, {
  path: ['branch_ids'], message: 'branch_required',
})
type TeacherFields = z.infer<typeof teacherSchema>

function TeacherForm({ teacher, path, branches, close, finish }: {
  teacher: Teacher | null; path: string; branches: Entry[]; close: () => void; finish: () => void
}) {
  const { t } = useLanguage()
  const form = useForm<TeacherFields>({
    resolver: zodResolver(teacherSchema),
    defaultValues: {
      email: teacher?.email ?? '', branch_ids: teacher?.branch_ids ?? [], active: teacher?.active ?? true,
      job_title: teacher?.job_title ?? '', notes: teacher?.notes ?? '',
    },
  })
  const { register, watch, setValue, formState: { errors } } = form
  const assigned = watch('branch_ids')
  return <RecordForm title={t(teacher ? 'editTeacher' : 'addTeacher')} form={form} onClose={close} onSaved={finish}
    action={({ email, ...values }) => teacher
      ? api(`${path}/${teacher.id}`, { method: 'PUT', body: values })
      : api(path, { method: 'POST', body: { ...values, email } })}>
    {teacher ? <p className="muted">{teacher.first_name} {teacher.last_name} · {teacher.email}</p>
      : <Field label={t('email')} hint={t('teacherLookup')} error={errors.email?.message}>
        <input {...register('email')} type="email" required aria-invalid={!!errors.email} />
      </Field>}
    <Field label={t('jobTitle')} error={errors.job_title?.message}><input {...register('job_title')} maxLength={120} aria-invalid={!!errors.job_title} /></Field>
    <fieldset className="checkbox-set">
      <legend>{t('assignedBranches')}</legend>
      {branches.filter(branch => branch.active || assigned.includes(branch.id)).map(branch => (
        <label className="check-row" key={branch.id}>
          <input type="checkbox" checked={assigned.includes(branch.id)} onChange={event => setValue('branch_ids',
            event.target.checked ? [...assigned, branch.id] : assigned.filter(id => id !== branch.id),
            { shouldDirty: true, shouldValidate: true })} />
          {branch.name}{!branch.active && ` · ${t('archived')}`}
        </label>
      ))}
      {errors.branch_ids?.message && <small className="field-error" role="alert">{t(errors.branch_ids.message)}</small>}
    </fieldset>
    <Field label={t('notes')} error={errors.notes?.message}><textarea {...register('notes')} maxLength={1000} rows={3} aria-invalid={!!errors.notes} /></Field>
    <label className="check-row"><input {...register('active')} type="checkbox" />{t('teacherAccess')}</label>
  </RecordForm>
}

function TeacherDirectory({ id }: { id: string }) {
  const { t } = useLanguage()
  const path = `/workspaces/${id}/teachers`
  const source = useDirectory<Teacher>(path)
  const branches = useBranches(`/workspaces/${id}/branches`)
  const [editor, edit] = useState<Teacher | null | undefined>(undefined)
  const [saved, setSaved] = useState(false)
  const close = () => edit(undefined)
  const finish = () => { close(); setSaved(true) }
  const columns: Column<Teacher>[] = [
    { header: t('teacherName'), render: item => <div className="table-name">
      <span className="avatar" aria-hidden="true">{item.first_name.slice(0, 1)}{item.last_name.slice(0, 1)}</span>
      <div><strong>{item.first_name} {item.last_name}</strong><small>{item.email}</small></div>
    </div> },
    { header: t('jobTitle'), render: item => item.job_title || '—' },
    { header: t('assignedBranches'), render: item => item.branch_ids.map(branchId => branches.data?.find(branch => branch.id === branchId)?.name)
      .filter(Boolean).join(', ') || t('unassigned') },
    { header: t('status'), render: item => <Status active={item.active} archival={false} /> },
    { header: t('actions'), actions: true, render: item => <RowActions edit={branches.data ? () => { setSaved(false); edit(item) } : undefined} /> },
  ]
  return <div className="page-stack">
    <PageHeading title={t('teachers')} description={t('teachersIntro')}
      action={branches.data && <AddButton label={t('addTeacher')} onClick={() => { setSaved(false); edit(null) }} />} />
    <Saved show={saved} />
    {branches.isPending ? <Loading /> : branches.isError
      ? <ErrorNote error={branches.error} retry={() => void branches.refetch()} />
      : <Directory source={source} columns={columns} label={t('teachers')} empty={t('noTeachers')} />}
    {editor !== undefined && branches.data && <TeacherForm teacher={editor} path={path} branches={branches.data} close={close} finish={finish} />}
  </div>
}

export function Teachers() {
  const { workspace } = useWorkspace()
  const { t } = useLanguage()
  return workspace ? <TeacherDirectory key={workspace.id} id={workspace.id} /> : <Empty message={t('noSchoolSelected')} />
}
