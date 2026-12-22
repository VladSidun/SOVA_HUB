
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { Globe2 } from 'lucide-react'
import type { Locale } from '../api/client'
import { en, uk, type Message } from './messages'

type Translate = (key: Message | string, values?: Record<string, string | number>) => string
const LanguageContext = createContext<{ locale: Locale; change: (locale: Locale) => void; t: Translate } | null>(null)

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [locale, setLocale] = useState<Locale>(() => localStorage.getItem('sova-locale') === 'en' ? 'en' : 'uk')
  const change = useCallback((next: Locale) => {
    localStorage.setItem('sova-locale', next)
    setLocale(next)
  }, [])
  useEffect(() => { document.documentElement.lang = locale }, [locale])
  const value = useMemo(() => {
    const t: Translate = (key, values) => {
      const dictionary = locale === 'en' ? en : uk
      const translation = Object.hasOwn(dictionary, key) ? dictionary[key as Message] : dictionary.invalid_value
      return translation.replace(/\{(\w+)\}/g, (placeholder, name: string) => String(values?.[name] ?? placeholder))
    }
    return { locale, change, t }
  }, [change, locale])
  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}

export function useLanguage() {
  const context = useContext(LanguageContext)
  if (!context) throw new Error('LanguageProvider is required')
  return context
}

export function LanguageSelect({ onSelect, className = '' }: {
  onSelect?: (locale: Locale) => void
  className?: string
}) {
  const { locale, change, t } = useLanguage()
  return (
    <label className={'language-select ' + className}>
      <Globe2 size={16} aria-hidden="true" />
      <select aria-label={t('language')} value={locale} onChange={event => {
        const next = event.target.value as Locale
        if (onSelect) onSelect(next)
        else change(next)
      }}>
        <option value="uk">UA</option>
        <option value="en">EN</option>
      </select>
    </label>
  )
}
