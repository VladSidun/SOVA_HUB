import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api, type WorkspaceOption } from '../api/client'
import type { Journal, Lesson, Mark, Note } from '../api/learning'
import { Button, Empty, ErrorNote, Field, Modal, Success } from '../components/ui'
import { useLanguage } from '../i18n/Language'
import { learningKey, learningPath, marks, QueryState, useSave } from './LearningShared'

export function LessonJournal({ event, space, close }: { event: Lesson; space: WorkspaceOption; close: () => void }) {
  const { t } = useLanguage()
  const path = learningPath(space) + '/lessons/' + event.id
  const journal = useQuery({ queryKey: [...learningKey(space), 'journal', event.id],
    queryFn: ({ signal }) => api<Journal>(path + '/journal', { signal }) })
  return <Modal title={t('journal') + ' · ' + event.title} onClose={close}>
    <QueryState pending={journal.isPending} error={journal.error} retry={() => void journal.refetch()}>
      {journal.data && <JournalForm key={journal.data.lesson.id + journal.data.lesson.status} journal={journal.data} space={space} path={path} />}
    </QueryState>
  </Modal>
}

function JournalForm({ journal, space, path }: { journal: Journal; space: WorkspaceOption; path: string }) {
  const { t } = useLanguage()
  const [topic, setTopic] = useState(journal.topic)
  const [scores, setScores] = useState<Record<string, Mark>>({})
  const [done, setDone] = useState(false)
  const [noteId, setNoteId] = useState<string | null>(null)
  const [participant, setParticipant] = useState('')
  const [note, setNote] = useState('')
  const [deleting, setDeleting] = useState<string | null>(null)
  const completed = journal.lesson.status === 'COMPLETED'
  const future = Date.parse(journal.lesson.starts_at) > Date.now()
  const attendance = useSave(space, () => api<Journal>(path + '/journal', { method: 'PUT', body: {
    topic, completed: true,
    marks: journal.participants.map(item => ({ participant_id: item.id, status: scores[item.id] ?? item.status })),
  } }), () => { setScores({}); setDone(true) })
  const notes = useSave(space, (remove?: string) => api(path + '/notes' + (remove || noteId ? '/' + (remove || noteId) : ''), {
    method: remove ? 'DELETE' : noteId ? 'PUT' : 'POST',
    ...(remove ? {} : { body: { body: note.trim(), participant_id: participant || null } }),
  }), () => { resetNote(); setDeleting(null); setDone(true) })
  function resetNote() { setNoteId(null); setNote(''); setParticipant('') }
  function editNote(item: Note) { setNoteId(item.id); setNote(item.body); setParticipant(item.participant_id ?? '') }
  return <div className="form-stack">
    {done && <Success>{t('saved')}</Success>}
    <ErrorNote error={attendance.error ?? notes.error} />
    {!journal.participants.length ? <Empty message={t('noMembers')} /> :
      <form className="form-stack" onSubmit={event => { event.preventDefault(); attendance.mutate() }}>
        <Field label={t('lessonTopic')}><input maxLength={120} value={topic} onChange={event => setTopic(event.target.value)} /></Field>
        <ul className="record-list">{journal.participants.map(person => <li key={person.id}>
          <Field label={person.name}><select value={scores[person.id] ?? person.status} onChange={event => setScores({ ...scores, [person.id]: event.target.value as Mark })}>
            {marks.map(mark => <option value={mark} key={mark}>{t(mark)}</option>)}
          </select></Field>
        </li>)}</ul>
        {!completed && future && <p>{t('lesson_in_future')}</p>}
        <Button type="submit" variant="primary" disabled={attendance.isPending || (!completed && future)}>{t(completed ? 'save' : 'completeLesson')}</Button>
      </form>}
    {completed && <>
      <h3>{t('lessonNotes')}</h3>
      {journal.notes.length > 0 && <ul className="record-list">{journal.notes.map(item => <li key={item.id}>
        <strong>{journal.participants.find(row => row.id === item.participant_id)?.name ?? t('wholeLesson')}</strong>
        <p>{item.body}</p>
        <div className="form-actions">
          {deleting === item.id ? <><span>{t('deleteNotePrompt')}</span>
            <Button onClick={() => setDeleting(null)}>{t('cancel')}</Button>
            <Button variant="primary" disabled={notes.isPending} onClick={() => notes.mutate(item.id)}>{t('confirm')}</Button></> :
            <><Button onClick={() => editNote(item)}>{t('edit')}</Button><Button onClick={() => setDeleting(item.id)}>{t('deleteNote')}</Button></>}
        </div>
      </li>)}</ul>}
      <form className="form-stack" onSubmit={event => { event.preventDefault(); if (note.trim()) notes.mutate(undefined) }}>
        <Field label={t('noteTarget')}><select value={participant} onChange={event => setParticipant(event.target.value)}>
          <option value="">{t('wholeLesson')}</option>
          {journal.participants.map(row => <option value={row.id} key={row.id}>{row.name}</option>)}
        </select></Field>
        <Field label={t('noteBody')}><textarea required rows={3} maxLength={4000} value={note} onChange={event => setNote(event.target.value)} /></Field>
        <div className="form-actions">{noteId && <Button onClick={resetNote}>{t('cancel')}</Button>}
          <Button type="submit" variant="primary" disabled={!note.trim() || notes.isPending}>{t(noteId ? 'save' : 'addNote')}</Button></div>
      </form>
    </>}
  </div>
}
