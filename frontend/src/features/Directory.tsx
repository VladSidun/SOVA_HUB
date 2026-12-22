
import { useState } from 'react'
import type { ReactNode } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Archive, Pencil, Plus } from 'lucide-react'
import type { FieldValues, UseFormReturn } from 'react-hook-form'
import { api, getChoices, getPage, pageSize } from '../api/client'
import type { Entry } from '../api/client'
import { directoryKey, refreshDirectory } from '../app/session'
import { applyFormError } from '../components/forms'
import { Button, Empty, ErrorNote, Loading, Modal, Pager, Success, Table } from '../components/ui'
import type { Column } from '../components/ui'
import { useLanguage } from '../i18n/Language'

export function useDirectory<T>(path: string) {
  const [index, setIndex] = useState(0)
  const query = useQuery({
    queryKey: [...directoryKey, path, index],
    queryFn: ({ signal }) => getPage<T>(path, index * pageSize, pageSize, signal),
  })
  return { query, index, move: setIndex }
}

export function useBranches(path: string) {
  return useQuery({
    queryKey: [...directoryKey, path, 'choices'],
    queryFn: ({ signal }) => getChoices<Entry>(path, signal),
  })
}

export function Directory<T extends { id: string }>({ source, columns, label, empty, action }: {
  source: ReturnType<typeof useDirectory<T>>; columns: Column<T>[]; label: string; empty: string; action?: ReactNode
}) {
  const { query, index, move } = source
  if (query.isPending) return <Loading />
  if (query.isError) return <ErrorNote error={query.error} retry={() => void query.refetch()} />
  return <>
    {query.data.items.length
      ? <Table records={query.data.items} columns={columns} label={label} />
      : <div className="panel"><Empty message={empty} action={action} /></div>}
    <Pager index={index} more={query.data.has_more} move={move} />
  </>
}

export function AddButton({ label, onClick }: { label: string; onClick: () => void }) {
  return <Button variant="primary" onClick={onClick}><Plus size={18} aria-hidden="true" />{label}</Button>
}

export function RowActions({ edit, archive, children }: { edit?: () => void; archive?: () => void; children?: ReactNode }) {
  const { t } = useLanguage()
  return <div className="row-actions">
    {children}
    {edit && <Button onClick={edit} variant="ghost" className="icon-button" aria-label={t('edit')} title={t('edit')}><Pencil size={17} /></Button>}
    {archive && <Button onClick={archive} variant="ghost" className="icon-button" aria-label={t('archive')} title={t('archive')}><Archive size={17} /></Button>}
  </div>
}

export function RecordForm<T extends FieldValues>({ title, form, action, onClose, onSaved, children }: {
  title: string; form: UseFormReturn<T>; action: (values: T) => Promise<unknown>;
  onClose: () => void; onSaved: () => void; children: ReactNode
}) {
  const { t } = useLanguage()
  const [failure, setFailure] = useState<unknown>(null)
  const { isSubmitting } = form.formState
  const submit = form.handleSubmit(async data => {
    setFailure(null)
    try {
      await action(data)
      await refreshDirectory()
      onSaved()
    } catch (error) {
      applyFormError(error, form.setError)
      setFailure(error)
    }
  })
  return <Modal title={title} onClose={onClose} busy={isSubmitting}>
    <form className="form-stack" onSubmit={submit} noValidate>
      {children}
      <ErrorNote error={failure} />
      <div className="form-actions">
        <Button onClick={onClose} disabled={isSubmitting}>{t('cancel')}</Button>
        <Button type="submit" variant="primary" disabled={isSubmitting}>{t(isSubmitting ? 'saving' : 'save')}</Button>
      </div>
    </form>
  </Modal>
}

export function ArchiveDialog({ name, title, path, onClose, onSaved }: {
  name: string; title: string; path: string; onClose: () => void; onSaved: () => void
}) {
  const { t } = useLanguage()
  const mutation = useMutation({
    mutationFn: () => api(path, { method: 'POST' }),
    onSuccess: async () => { await refreshDirectory(); onSaved() },
  })
  return <Modal title={title} onClose={onClose} busy={mutation.isPending}>
    <p className="muted">{t('archivePrompt', { name })}</p>
    <ErrorNote error={mutation.error} />
    <div className="form-actions">
      <Button onClick={onClose} disabled={mutation.isPending}>{t('cancel')}</Button>
      <Button variant="primary" onClick={() => mutation.mutate()} disabled={mutation.isPending}>
        <Archive size={17} />{t(mutation.isPending ? 'saving' : 'archive')}
      </Button>
    </div>
  </Modal>
}

export function Saved({ show }: { show: boolean }) {
  const { t } = useLanguage()
  return show ? <Success>{t('saved')}</Success> : null
}
