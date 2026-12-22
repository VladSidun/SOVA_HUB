
import { useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { api, type Account } from '../api/client'
import { applyFormError, emailInput, enteredPassword, passwordInput, profileShape } from '../components/forms'
import { Brand, BrandMark, Button, ErrorNote, Field, Success } from '../components/ui'
import { LanguageSelect, useLanguage } from '../i18n/Language'

const signUp = z.object({
  ...profileShape, password: passwordInput, password_confirmation: passwordInput,
}).refine(data => data.password === data.password_confirmation, {
  path: ['password_confirmation'], message: 'password_mismatch',
})
const signIn = z.object({ email: emailInput, password: enteredPassword })
type AuthFields = { email: string; password: string; first_name?: string; last_name?: string; password_confirmation?: string }

export function AuthPage({ registerMode, authenticated }: { registerMode: boolean; authenticated: (account: Account) => void }) {
  const { t, locale } = useLanguage()
  const location = useLocation()
  const [failure, setFailure] = useState<unknown>(null)
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<AuthFields>({
    resolver: zodResolver(registerMode ? signUp : signIn),
  })
  const submit = handleSubmit(async values => {
    setFailure(null)
    try {
      const account = await api<Account>(registerMode ? '/auth/register' : '/auth/login', {
        method: 'POST', body: registerMode ? { ...values, locale } : values,
      })
      authenticated(account)
    } catch (error) {
      applyFormError(error, setError)
      setFailure(error)
    }
  })

  return <div className="auth-grid">
    <aside className="auth-side">
      <div className="auth-side-content">
        <BrandMark />
        <p className="auth-headline">{t('authHeadline')}</p>
        <p>{t('authDescription')}</p>
      </div>
    </aside>
    <main className="auth-main">
      <header className="auth-header"><Brand /><LanguageSelect /></header>
      <section className="auth-content">
        <div className="auth-title">
          <h1>{t(registerMode ? 'registerTitle' : 'loginTitle')}</h1>
          <p>{t(registerMode ? 'registerIntro' : 'loginIntro')}</p>
        </div>
        {location.state?.passwordChanged && <Success>{t('passwordChanged')}</Success>}
        <form onSubmit={submit} noValidate className="form-stack">
          {registerMode && <div className="form-row">
            <Field label={t('firstName')} error={errors.first_name?.message}>
              <input {...register('first_name')} autoComplete="given-name" required aria-invalid={!!errors.first_name} />
            </Field>
            <Field label={t('lastName')} error={errors.last_name?.message}>
              <input {...register('last_name')} autoComplete="family-name" required aria-invalid={!!errors.last_name} />
            </Field>
          </div>}
          <Field label={t('email')} error={errors.email?.message}>
            <input {...register('email')} type="email" autoComplete="email" required aria-invalid={!!errors.email} />
          </Field>
          <Field label={t('password')} hint={registerMode ? t('passwordHint') : undefined} error={errors.password?.message}>
            <input {...register('password')} type="password" autoComplete={registerMode ? 'new-password' : 'current-password'}
              required aria-invalid={!!errors.password} />
          </Field>
          {registerMode && <Field label={t('confirmPassword')} error={errors.password_confirmation?.message}>
            <input {...register('password_confirmation')} type="password" autoComplete="new-password"
              required aria-invalid={!!errors.password_confirmation} />
          </Field>}
          <ErrorNote error={failure} />
          <Button type="submit" variant="primary" disabled={isSubmitting} className="auth-submit">
            {t(isSubmitting ? 'loading' : registerMode ? 'register' : 'login')}<ArrowRight size={18} aria-hidden="true" />
          </Button>
        </form>
        <div className="auth-link">
          {t(registerMode ? 'haveAccount' : 'noAccount')} <Link to={registerMode ? '/login' : '/register'}>{t(registerMode ? 'login' : 'register')}</Link>
        </div>
      </section>
    </main>
  </div>
}
