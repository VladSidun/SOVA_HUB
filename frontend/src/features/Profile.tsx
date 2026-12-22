
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { useNavigate } from 'react-router-dom'
import { z } from 'zod'
import { api, type Account } from '../api/client'
import { accountKey, queryClient, setAccount } from '../app/session'
import { applyFormError, enteredPassword, passwordInput, profileShape } from '../components/forms'
import { Button, ErrorNote, Field, PageHeading, Success } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { useWorkspace } from '../layouts/AppLayout'

const profileSchema = z.object(profileShape)
const passwordSchema = z.object({
  current_password: enteredPassword,
  password: passwordInput,
  password_confirmation: passwordInput,
}).refine(data => data.password === data.password_confirmation, {
  path: ['password_confirmation'], message: 'password_mismatch',
})

function ProfileDetails({ account }: { account: Account }) {
  const { t } = useLanguage()
  const [failure, setFailure] = useState<unknown>(null)
  const [saved, setSaved] = useState(false)
  const { register, handleSubmit, reset, setError, formState: { errors, isSubmitting } } = useForm({
    resolver: zodResolver(profileSchema),
    defaultValues: { first_name: account.first_name, last_name: account.last_name, email: account.email },
  })
  const submit = handleSubmit(async body => {
    setSaved(false)
    setFailure(null)
    try {
      const updated = await api<Account>('/me', { method: 'PATCH', body })
      queryClient.setQueryData(accountKey, updated)
      reset({ first_name: updated.first_name, last_name: updated.last_name, email: updated.email })
      setSaved(true)
    } catch (error) {
      applyFormError(error, setError)
      setFailure(error)
    }
  })
  return <section className="panel settings-panel">
    <h2>{t('accountDetails')}</h2>
    <form className="form-stack" noValidate onSubmit={submit}>
      <div className="form-row">
        <Field label={t('firstName')} error={errors.first_name?.message}><input {...register('first_name')} required autoComplete="given-name" aria-invalid={!!errors.first_name} /></Field>
        <Field label={t('lastName')} error={errors.last_name?.message}><input {...register('last_name')} required autoComplete="family-name" aria-invalid={!!errors.last_name} /></Field>
      </div>
      <Field label={t('email')} error={errors.email?.message}><input {...register('email')} type="email" autoComplete="email" required aria-invalid={!!errors.email} /></Field>
      <ErrorNote error={failure} />
      {saved && <Success>{t('saved')}</Success>}
      <div className="form-actions settings-actions"><Button variant="primary" type="submit" disabled={isSubmitting}>{t(isSubmitting ? 'saving' : 'save')}</Button></div>
    </form>
  </section>
}

function ProfilePassword() {
  const { t } = useLanguage()
  const navigate = useNavigate()
  const [failure, setFailure] = useState<unknown>(null)
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm({ resolver: zodResolver(passwordSchema) })
  const submit = handleSubmit(async body => {
    setFailure(null)
    try {
      await api('/me/password', { method: 'PUT', body })
      setAccount(null)
      navigate('/login', { replace: true, state: { passwordChanged: true } })
    } catch (error) {
      applyFormError(error, setError)
      setFailure(error)
    }
  })
  return <section className="panel settings-panel">
    <h2>{t('passwordSection')}</h2>
    <p className="muted">{t('passwordDescription')}</p>
    <form className="form-stack" noValidate onSubmit={submit}>
      <Field label={t('currentPassword')} error={errors.current_password?.message}>
        <input {...register('current_password')} type="password" autoComplete="current-password" required aria-invalid={!!errors.current_password} />
      </Field>
      <div className="form-row">
        <Field label={t('newPassword')} hint={t('passwordHint')} error={errors.password?.message}>
          <input {...register('password')} type="password" autoComplete="new-password" required aria-invalid={!!errors.password} />
        </Field>
        <Field label={t('confirmPassword')} error={errors.password_confirmation?.message}>
          <input {...register('password_confirmation')} type="password" autoComplete="new-password" required aria-invalid={!!errors.password_confirmation} />
        </Field>
      </div>
      <ErrorNote error={failure} />
      <div className="form-actions settings-actions"><Button variant="primary" type="submit" disabled={isSubmitting}>{t(isSubmitting ? 'saving' : 'save')}</Button></div>
    </form>
  </section>
}

export function Profile() {
  const { account } = useWorkspace()
  const { t } = useLanguage()
  return <div className="page-stack profile-page">
    <PageHeading title={t('profile')} />
    <ProfileDetails account={account} />
    <ProfilePassword />
  </div>
}
