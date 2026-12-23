
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import '@fontsource-variable/manrope'
import { LanguageProvider } from '../i18n/Language'
import { App } from './App'
import { queryClient } from './session'
import './styles.css'
import './learning.css'
import './finance.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <LanguageProvider>
        <BrowserRouter><App /></BrowserRouter>
      </LanguageProvider>
    </QueryClientProvider>
  </StrictMode>,
)
