
import { lazy, Suspense, useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link, Navigate, Route, Routes } from 'react-router-dom'
import { ErrorNote, Loading } from '../components/ui'
import { AuthPage } from '../features/AuthPage'
import { Locations } from '../features/Locations'
import { Profile } from '../features/Profile'
import { Schools } from '../features/Schools'
import { Teachers } from '../features/Teachers'
import { useLanguage } from '../i18n/Language'
import { AppLayout, useWorkspace } from '../layouts/AppLayout'
import type { Account } from '../api/client'
import { accountKey, getAccount, setAccount } from './session'

const Students = lazy(() => import('../features/Students').then(module => ({ default: module.Students })))
const Dashboard = lazy(() => import('../features/Dashboard').then(module => ({ default: module.Dashboard })))
const Groups = lazy(() => import('../features/Groups').then(module => ({ default: module.Groups })))
const Calendar = lazy(() => import('../features/Calendar').then(module => ({ default: module.Calendar })))
const Payments = lazy(() => import('../features/Payments').then(module => ({ default: module.Payments })))
const Analytics = lazy(() => import('../features/Analytics').then(module => ({ default: module.Analytics })))

function RoomsRoute() {
  const { account, workspace } = useWorkspace()
  if (account.role !== 'ADMIN' && workspace?.kind !== 'PERSONAL') return <Navigate to="/" replace />
  return <Locations kind="rooms" />
}

function MissingPage() {
  const { t } = useLanguage()
  return <div className="empty"><h1>{t('pageMissing')}</h1><Link to="/">{t('goHome')}</Link></div>
}

export function App() {
  const [passwordChanged, setPasswordChanged] = useState(false)
  function authenticated(account: Account) {
    setPasswordChanged(false)
    setAccount(account)
  }
  function endAfterPasswordChange() {
    setPasswordChanged(true)
    setAccount(null)
  }
  const query = useQuery({ queryKey: accountKey, queryFn: ({ signal }) => getAccount(signal) })
  useEffect(() => {
    const onExpired = () => setAccount(null)
    window.addEventListener('sova-session-ended', onExpired)
    return () => window.removeEventListener('sova-session-ended', onExpired)
  }, [])
  if (query.isPending) return <main className="startup"><Loading /></main>
  if (query.isError) return <main className="startup"><ErrorNote error={query.error} retry={() => void query.refetch()} /></main>
  const account = query.data
  if (!account) return <Routes>
    <Route path="/login" element={<AuthPage key="login" registerMode={false} authenticated={authenticated} passwordChanged={passwordChanged} />} />
    <Route path="/register" element={<AuthPage key="register" registerMode authenticated={authenticated} />} />
    <Route path="*" element={<Navigate to="/login" replace />} />
  </Routes>

  return <Routes>
    <Route element={<AppLayout key={account.id} account={account} endAfterPasswordChange={endAfterPasswordChange} />}>
      <Route index element={<Suspense fallback={<Loading />}><Dashboard /></Suspense>} />
      <Route path="/students" element={<Suspense fallback={<Loading />}><Students /></Suspense>} />
      <Route path="/groups" element={<Suspense fallback={<Loading />}><Groups /></Suspense>} />
      <Route path="/calendar" element={<Suspense fallback={<Loading />}><Calendar /></Suspense>} />
      <Route path="/payments" element={<Suspense fallback={<Loading />}><Payments /></Suspense>} />
      <Route path="/analytics" element={<Suspense fallback={<Loading />}><Analytics /></Suspense>} />
      <Route path="/profile" element={<Profile />} />
      <Route path="/rooms" element={<RoomsRoute />} />
      {account.role === 'ADMIN' && <>
        <Route path="/schools" element={<Schools />} />
        <Route path="/branches" element={<Locations kind="branches" />} />
        <Route path="/teachers" element={<Teachers />} />
      </>}
      <Route path="*" element={<MissingPage />} />
    </Route>
    <Route path="/login" element={<Navigate to="/" replace />} />
    <Route path="/register" element={<Navigate to="/" replace />} />
  </Routes>
}
