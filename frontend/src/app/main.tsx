
import { Component, StrictMode, type ReactNode } from 'react'
import { createRoot } from 'react-dom/client'
import { QueryClientProvider } from '@tanstack/react-query'
import { BrowserRouter } from 'react-router-dom'
import '@fontsource-variable/manrope'
import { ErrorNote } from '../components/ui'
import { LanguageProvider } from '../i18n/Language'
import { App } from './App'
import { queryClient } from './session'
import './styles.css'
import './learning.css'
import './finance.css'

class AppBoundary extends Component<{ children: ReactNode }, { error: Error | null }> {
  state = { error: null }

  static getDerivedStateFromError(error: Error) {
    return { error }
  }

  render() {
    if (this.state.error) {
      return <main className="startup">
        <ErrorNote error={this.state.error} retry={() => window.location.reload()} />
      </main>
    }
    return this.props.children
  }
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <LanguageProvider>
        <AppBoundary><BrowserRouter><App /></BrowserRouter></AppBoundary>
      </LanguageProvider>
    </QueryClientProvider>
  </StrictMode>,
)
