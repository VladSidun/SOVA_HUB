import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, type WorkspaceOption } from '../api/client'
import type { Tariff, TariffInput } from '../api/finance'
import type { BillingMode, Format } from '../api/learning'
import { Button, ErrorNote, Field } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { dayText, FormActions, learningKey, learningPath, localDay, QueryState, useSave } from './LearningShared'
import { money } from './FinanceShared'

function useTariffs(space: WorkspaceOption, id: string) {
  return useQuery({
    queryKey: [...learningKey(space), 'tariffs', id],
    queryFn: ({ signal }) => api<Tariff[]>(learningPath(space) + '/formats/' + id + '/tariffs', { signal }),
  })
}

export function CurrentRate({ space, format }: { space: WorkspaceOption; format: Format }) {
  const { t, locale } = useLanguage()
  const query = useTariffs(space, format.id)
  const today = localDay(new Date(), space.timezone)
  const tariff = query.data?.find(row => row.effective_from <= today)
  if (query.isPending) return <span>{t('loading')}</span>
  if (query.isError) return <ErrorNote error={query.error} retry={() => void query.refetch()} />
  return <span>{tariff ? money(tariff.rate, locale) + ' · ' + t(tariff.billing_mode) : t('MISSING_TARIFF')}</span>
}

export function TariffFields({ value, onChange, optional = false }: {
  value: TariffInput; onChange: (value: TariffInput) => void; optional?: boolean
}) {
  const { t } = useLanguage()
  return <div className="form-stack">
    <p className="muted">{t('tariffHint')}</p>
    <div className="learning-form">
      <Field label={t(value.billing_mode === 'MONTHLY' ? 'rateMonth' : 'rateLesson')}>
        <input type="number" step="0.01" min="0.01" max="9999999999.99" required={!optional} value={value.rate}
          onChange={event => onChange({ ...value, rate: event.target.value })} />
      </Field>
      <Field label={t('effective_from')}><input type="date" required={!optional || !!value.rate} value={value.effective_from}
        onChange={event => onChange({ ...value, effective_from: event.target.value })} /></Field>
    </div>
  </div>
}

export function TariffHistory({ space, format }: { space: WorkspaceOption; format: Format }) {
  const { t, locale } = useLanguage()
  const [editing, setEditing] = useState<Tariff | null>(null)
  const [removing, setRemoving] = useState<Tariff | null>(null)
  const query = useTariffs(space, format.id)
  const today = localDay(new Date(), space.timezone)
  const path = learningPath(space) + '/formats/' + format.id + '/tariffs'
  const edit = useSave(space, (body: TariffInput) => api(path + '/' + editing?.id, { method: 'PUT', body }), () => setEditing(null))
  const remove = useSave(space, (id: string) => api(path + '/' + id, { method: 'DELETE' }), () => setRemoving(null))
  return <section className="form-stack">
    <h3>{t('tariffHistory')}</h3>
    <QueryState pending={query.isPending} error={query.error} retry={() => void query.refetch()}>
      {!query.data?.length && <p className="muted">{t('MISSING_TARIFF')}</p>}
      <ul className="finance-history">{query.data?.map(item => <li key={item.id}>
        <strong>{money(item.rate, locale)} · {t(item.billing_mode)}</strong><span>{dayText(item.effective_from, locale)}</span>
        {item.effective_from > today && !editing && !removing &&
          <div className="form-actions finance-actions">
            <Button onClick={() => { edit.reset(); setEditing(item) }}>{t('editTariff')}</Button>
            <Button onClick={() => { remove.reset(); setRemoving(item) }}>{t('delete')}</Button>
          </div>}
      </li>)}</ul>
      {removing && <div className="finance-editor form-stack">
        <p>{t('removeTariff')}</p><ErrorNote error={remove.error} />
        <div className="form-actions finance-actions">
          <Button onClick={() => setRemoving(null)} disabled={remove.isPending}>{t('cancel')}</Button>
          <Button variant="primary" disabled={remove.isPending} onClick={() => remove.mutate(removing.id)}>{t('delete')}</Button>
        </div>
      </div>}
      {editing && <form className="finance-editor form-stack" onSubmit={event => {
        event.preventDefault()
        edit.mutate({ rate: editing.rate, billing_mode: editing.billing_mode, effective_from: editing.effective_from })
      }}>
        <ErrorNote error={edit.error} />
        <Field label={t('billing_mode')}><select value={editing.billing_mode} onChange={event => setEditing({ ...editing, billing_mode: event.target.value as BillingMode })}>
          <option value="MONTHLY">{t('MONTHLY')}</option><option value="PER_LESSON">{t('PER_LESSON')}</option>
        </select></Field>
        <TariffFields value={editing} onChange={value => setEditing({ ...editing, ...value })} />
        <FormActions close={() => setEditing(null)} busy={edit.isPending} />
      </form>}
    </QueryState>
  </section>
}
