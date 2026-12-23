import type { BillingMode } from './learning'

export const amountKeys = ['expected', 'received', 'remainder', 'surplus'] as const
export const paymentStatuses = ['UNPAID', 'PARTIAL', 'PAID', 'ADVANCE', 'NOT_REQUIRED', 'NO_CHARGES', 'MISSING_TARIFF'] as const
export type PaymentStatus = typeof paymentStatuses[number]
export type Amounts = Record<typeof amountKeys[number], string>

export interface BillingRow extends Amounts {
  student_id: string
  name: string
  period: string
  format: string | null
  preset: string | null
  unit: string | null
  status: PaymentStatus
}

export interface Payment {
  id: string
  amount: string
  paid_on: string
  comment: string
  voided_at: string | null
  void_reason: string | null
}

export interface Charge {
  id: string
  amount: string
  kind: BillingMode | 'ADJUSTMENT'
  tariff_id: string | null
  service_on: string
  reason: string
  active: boolean
  changes: { at: string; active: boolean }[]
}

export interface BillingDetail extends BillingRow {
  payments: Payment[]
  charges: Charge[]
}

export interface MatrixRow {
  student_id: string
  name: string
  cells: Record<string, BillingRow>
}

export interface FinanceTotals extends Amounts {
  debtors: number
  missing: number
}

export interface BillingPage {
  items: (BillingRow | MatrixRow)[]
  has_more: boolean
  totals: FinanceTotals
}

export interface Insight extends FinanceTotals {
  period: string
  active_students: number | null
  active_pairs: number | null
  active_groups: number | null
  planned: number
  completed: number
  planned_hours: number
  completed_hours: number
  attendance: number | null
  has_finance: boolean
}

export interface TariffInput {
  billing_mode: BillingMode
  rate: string
  effective_from: string
}

export type Tariff = TariffInput & { id: string }
