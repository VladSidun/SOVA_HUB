
import { cloneElement, useEffect, useId, useRef } from 'react'
import type { ButtonHTMLAttributes, ReactElement, ReactNode } from 'react'
import { AlertCircle, Archive, Check, ChevronLeft, ChevronRight, CircleOff, Inbox, LoaderCircle, X } from 'lucide-react'
import { ApiError } from '../api/client'
import { useLanguage } from '../i18n/Language'
import logo from '../../../assets/SOVA_LOGO.jpg'

export function Brand() {
  return <span className="brand"><img src={logo} width={38} height={38} alt="" /><span>Sova <b>HUB</b></span></span>
}

export function BrandMark() {
  return <img src={logo} className="brand-mark" width={180} height={180} alt="Sova HUB" />
}

export function Button({ variant = 'secondary', className = '', type = 'button', ...props }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: 'primary' | 'secondary' | 'ghost' }) {
  return <button type={type} className={`button button-${variant} ${className}`} {...props} />
}

export function Field({ label, error, hint, children }: {
  label: string; error?: string; hint?: string
  children: ReactElement<{ id?: string; 'aria-describedby'?: string }>
}) {
  const { t } = useLanguage()
  const generated = useId()
  const id = children.props.id ?? generated
  const describedBy = [hint && id + '-hint', error && id + '-error'].filter(Boolean).join(' ')
  return <div className="field">
    <label htmlFor={id}>{label}</label>
    {cloneElement(children, { id, 'aria-describedby': describedBy || undefined })}
    {hint && <small id={id + '-hint'}>{hint}</small>}
    {error && <small id={id + '-error'} className="field-error" role="alert"><AlertCircle size={14} />{t(error)}</small>}
  </div>
}

export function ErrorNote({ error, retry }: { error: unknown; retry?: () => void }) {
  const { t } = useLanguage()
  if (!error) return null
  const code = error instanceof ApiError ? error.code : 'server_error'
  return <div className="notice notice-error" role="alert">
    <AlertCircle size={19} aria-hidden="true" /><span>{t(code)}</span>
    {retry && <Button onClick={retry}>{t('retry')}</Button>}
  </div>
}

export function Success({ children }: { children: ReactNode }) {
  return <div className="notice notice-success" role="status"><Check size={17} aria-hidden="true" />{children}</div>
}

export function Loading() {
  const { t } = useLanguage()
  return <div className="empty" role="status"><LoaderCircle className="spinner" size={22} aria-hidden="true" />{t('loading')}</div>
}

export function Empty({ message, action }: { message: string; action?: ReactNode }) {
  return <div className="empty"><span className="icon-tile"><Inbox size={21} aria-hidden="true" /></span><strong>{message}</strong>{action}</div>
}

export function Status({ active, archival = true }: { active: boolean; archival?: boolean }) {
  const { t } = useLanguage()
  const Icon = active ? Check : archival ? Archive : CircleOff
  return <span className={`status ${active ? 'status-active' : ''}`}>
    <Icon size={13} aria-hidden="true" />{t(active ? 'active' : archival ? 'archived' : 'inactive')}
  </span>
}

export function PageHeading({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <div className="page-heading">
    <div><h1>{title}</h1>{description && <p>{description}</p>}</div>
    {action}
  </div>
}

export interface Column<T> {
  header: string
  render: (record: T) => ReactNode
  actions?: boolean
}

export function Table<T extends { id: string }>({ columns, records, label }: {
  columns: Column<T>[]; records: T[]; label: string
}) {
  return <div className="table-panel">
    <table className="data-table" aria-label={label} role="table">
      <thead role="rowgroup"><tr role="row">{columns.map(column => (
        <th className={column.actions ? 'table-actions' : ''} scope="col" role="columnheader" key={column.header}>{column.header}</th>
      ))}</tr></thead>
      <tbody role="rowgroup">{records.map(record => <tr key={record.id} role="row">
        {columns.map((column, index) => <td className={column.actions ? 'table-actions' : ''} key={column.header} role="cell">
          {index > 0 && !column.actions && <span className="mobile-field" aria-hidden="true">{column.header}</span>}
          {column.render(record)}
        </td>)}
      </tr>)}</tbody>
    </table>
  </div>
}

export function Pager({ index, more, move }: { index: number; more: boolean; move: (index: number) => void }) {
  const { t } = useLanguage()
  if (!index && !more) return null
  return <div className="pager">
    <Button disabled={!index} onClick={() => move(index - 1)}><ChevronLeft size={16} />{t('previous')}</Button>
    <span>{t('page', { number: index + 1 })}</span>
    <Button disabled={!more} onClick={() => move(index + 1)}>{t('next')}<ChevronRight size={16} /></Button>
  </div>
}

export function Modal({ title, onClose, children, busy = false }: {
  title: string; onClose: () => void; children: ReactNode; busy?: boolean
}) {
  const ref = useRef<HTMLDialogElement>(null)
  const titleId = useId()
  const { t } = useLanguage()
  useEffect(() => {
    const dialog = ref.current
    dialog?.showModal()
    return () => { if (dialog?.open) dialog.close() }
  }, [])
  return <dialog ref={ref} className="modal" aria-labelledby={titleId} onCancel={event => {
    event.preventDefault()
    if (!busy) onClose()
  }}>
    <div className="modal-inner">
      <div className="modal-heading">
        <h2 id={titleId}>{title}</h2>
        <Button aria-label={t('close')} variant="ghost" className="icon-button" onClick={onClose} disabled={busy}><X size={20} /></Button>
      </div>
      {children}
    </div>
  </dialog>
}
