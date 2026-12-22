from datetime import date, time
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, HttpUrl, StringConstraints

from app.core.validation import LocalTime, Name
from app.models.schedule import AttendanceStatus
from app.schemas.learning import Input, Placement

EditScope = Literal["one", "future"]


class OccurrenceAdjustment(Input):
    recurrence_date: date
    day: date
    start_time: LocalTime
    end_time: LocalTime
    room_id: UUID | None = None


class LessonInput(Placement):
    title: Name
    student_id: UUID | None = None
    unit_id: UUID | None = None
    day: date
    start_time: LocalTime
    end_time: LocalTime
    mode: Literal["ONLINE", "OFFLINE"]
    room_id: UUID | None = None
    online_url: HttpUrl | None = None
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=4000)
    ] = ""
    weekdays: list[Annotated[int, Field(ge=0, le=6)]] = Field(
        default_factory=list, max_length=7
    )
    until: date | None = None
    scope: EditScope = "one"
    confirm_conflicts: bool = False
    adjustment: OccurrenceAdjustment | None = None


class AttendanceMark(Input):
    participant_id: UUID
    status: AttendanceStatus


class JournalInput(Input):
    completed: bool = False
    topic: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] = ""
    marks: list[AttendanceMark] = Field(default_factory=list, max_length=8)


class NoteInput(Input):
    participant_id: UUID | None = None
    body: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)
    ]


def local_time(value: time):
    return value.strftime("%H:%M")
