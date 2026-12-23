import type { Entry, Room } from './client'

export interface Placement {
  teacher_id: string | null
  branch_id: string | null
}
export type StudentStatus = 'ACTIVE' | 'PAUSED' | 'ARCHIVED'
export const levels = ['A0', 'A1', 'A2', 'B1', 'B2', 'C1', 'C2']

export interface StudentInput extends Placement {
  first_name: string
  last_name: string
  middle_name: string
  birth_date: string
  level: string | null
  education: string
  grade: string
  city: string
  email: string | null
  phone: string | null
  guardian_phone: string | null
  profile_notes: string
  status: StudentStatus
}
export interface Student extends StudentInput {
  id: string
  age: number
  created_at: string
  format_id: string | null
  unit_id: string | null
  contact_warning: boolean
}
export type BillingMode = 'MONTHLY' | 'PER_LESSON'
export interface Format extends Entry {
  preset: 'INDIVIDUAL' | 'PAIR' | 'GROUP' | null
  capacity: number
  billing_mode: BillingMode
}
export interface Unit extends Placement, Entry {
  format_id: string
  level: string | null
  capacity: number
  member_count: number
}
export interface Choices {
  teachers: (Entry & { branch_ids: string[] })[]
  branches: Entry[]
  rooms: Room[]
}
export interface History {
  statuses: (Placement & { id: string; status: StudentStatus; changed_at: string; effective_on: string })[]
  enrollments: { id: string; starts_on: string; ends_on: string | null; format_id: string; unit_id: string | null }[]
}
export type LessonStatus = 'PLANNED' | 'COMPLETED' | 'CANCELLED' | 'RESCHEDULED'
export type Mark = 'PRESENT' | 'ABSENT' | 'LATE' | 'RESCHEDULED' | 'NOT_MARKED'
export type Mode = 'ONLINE' | 'OFFLINE'
export interface EventSummary extends Placement {
  id: string
  title?: string
  target?: string
  starts_at: string
  ends_at: string
  status: LessonStatus
  mode: Mode
  room_id: string | null
  room: string | null
  teacher: string | null
  editable: boolean
  conflicts: string[]
  roster_empty?: boolean
}
export interface LessonInput extends Placement {
  title: string
  day: string
  start_time: string
  end_time: string
  mode: Mode
  room_id: string | null
  online_url: string | null
  student_id: string | null
  unit_id: string | null
  description: string
  weekdays: number[]
  until: string | null
  scope: 'one' | 'future'
  confirm_conflicts: boolean
  adjustment: { recurrence_date: string; day: string; start_time: string; end_time: string; room_id: string | null } | null
}
export interface Lesson extends Omit<LessonInput, 'scope' | 'confirm_conflicts' | 'adjustment'> {
  id: string
  status: LessonStatus
  series_id: string | null
  starts_at: string
  ends_at: string
  original_starts_at: string | null
  recurrence_date: string | null
}
export interface ScheduleWarning {
  series: boolean
  checked_through: string
  suggested_for: string
  recurrence_date: string
  warnings: { starts_at: string; ends_at: string; reasons: string[] }[]
  alternatives: {
    starts_at: string; ends_at: string; room_id: string | null
    day: string; start_time: string; end_time: string; reason: string
  }[]
}
export interface Note {
  id: string
  participant_id: string | null
  body: string
  updated_at: string
}
export interface Journal {
  lesson: Lesson
  topic: string
  participants: { id: string; student_id: string; name: string; status: Mark }[]
  notes: Note[]
}
export interface AttendanceHistory {
  rate: number | null
  marked: number
  consecutive_absences: number
  items: { id: string; title: string; starts_at: string; topic: string; status: Mark }[]
}
export interface StudentNote extends Note {
  title: string
  starts_at: string
}
export interface LearningSummary {
  active_students: number
  active_units: number
  planned_today: number
  attendance: number | null
  today: EventSummary[]
  next: EventSummary | null
  conflicts: number
  unmarked_journals: number
  unmarked_items: EventSummary[]
}
