
import type { FieldValues, Path, UseFormSetError } from 'react-hook-form'
import { z } from 'zod'
import { ApiError } from '../api/client'

export const nameInput = z.string().trim().min(1, 'invalid_value').max(120, 'invalid_value')
export const emailInput = z.string().trim().max(254, 'invalid_email').pipe(z.email('invalid_email'))
export const passwordInput = z.string().min(8, 'invalid_value').max(128, 'invalid_value')
export const enteredPassword = z.string().min(1, 'invalid_value').max(128, 'invalid_value')

export const profileShape = {
  first_name: nameInput,
  last_name: nameInput,
  email: emailInput,
}

export function applyFormError<T extends FieldValues>(error: unknown, setError: UseFormSetError<T>) {
  if (error instanceof ApiError) {
    for (const [field, code] of Object.entries(error.fields)) {
      if (field !== 'form') setError(field as Path<T>, { type: 'server', message: code })
    }
  }
}
