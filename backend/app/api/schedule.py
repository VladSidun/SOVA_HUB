from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request

from app.api.dependencies import DB, CurrentUser
from app.schemas.schedule import EditScope, JournalInput, LessonInput, NoteInput
from app.services.access import authorize_workspace
from app.services.journal import JournalService

router = APIRouter(prefix="/workspaces/{workspace_id}", tags=["schedule"])


def schedule_service(workspace_id: UUID, db: DB, user: CurrentUser, request: Request):
    # Calendar and journal reads can materialize occurrences or refresh their roster.
    lock = request.method != "GET" or request.url.path.endswith(
        ("/calendar", "/journal", "/learning-summary")
    )
    return JournalService(db, authorize_workspace(db, user, workspace_id, lock=lock))


Schedule = Annotated[JournalService, Depends(schedule_service)]


@router.get("/calendar")
def calendar(
    service: Schedule,
    first: date,
    last: date,
    shared: bool = False,
    teacher_id: UUID | None = None,
    branch_id: UUID | None = None,
    room_id: UUID | None = None,
):
    return service.list(first, last, shared, teacher_id, branch_id, room_id)


@router.get("/learning-summary")
def summary(
    service: Schedule, teacher_id: UUID | None = None, branch_id: UUID | None = None
):
    return service.summary(teacher_id, branch_id)


@router.post("/lessons", status_code=201)
def create_lesson(data: LessonInput, service: Schedule):
    return service.save(data)


@router.get("/lessons/{event_id}")
def get_lesson(event_id: UUID, service: Schedule):
    return service.details(service.editable(event_id))


@router.put("/lessons/{event_id}")
def update_lesson(event_id: UUID, data: LessonInput, service: Schedule):
    return service.save(data, event_id)


@router.post("/lessons/{event_id}/cancel")
def cancel_lesson(event_id: UUID, service: Schedule, scope: EditScope = "one"):
    return service.cancel(event_id, scope)


@router.delete("/lessons/{event_id}", status_code=204)
def delete_lesson(event_id: UUID, service: Schedule):
    service.delete(event_id)


@router.get("/lessons/{event_id}/journal")
def journal(event_id: UUID, service: Schedule):
    return service.journal(event_id)


@router.put("/lessons/{event_id}/journal")
def update_journal(event_id: UUID, data: JournalInput, service: Schedule):
    return service.update_journal(event_id, data)


@router.post("/lessons/{event_id}/notes", status_code=201)
def create_note(event_id: UUID, data: NoteInput, service: Schedule):
    return service.note(event_id, None, data)


@router.put("/lessons/{event_id}/notes/{note_id}")
def update_note(event_id: UUID, note_id: UUID, data: NoteInput, service: Schedule):
    return service.note(event_id, note_id, data)


@router.delete("/lessons/{event_id}/notes/{note_id}", status_code=204)
def delete_note(event_id: UUID, note_id: UUID, service: Schedule):
    service.note(event_id, note_id, None)


@router.get("/students/{student_id}/attendance")
def student_attendance(student_id: UUID, service: Schedule):
    return service.student_attendance(student_id)


@router.get("/students/{student_id}/notes")
def student_notes(student_id: UUID, service: Schedule):
    return service.student_notes(student_id)
