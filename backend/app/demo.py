"""Populate a fresh local database with fictional data for the release demo."""

import argparse
from datetime import UTC, date, datetime, time, timedelta
from secrets import token_urlsafe
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import select, text

from app.db.session import SessionLocal, engine
from app.db.transactions import persist
from app.models.foundation import Branch, User, Workspace
from app.models.learning import LearningFormat
from app.schemas.account import Signup
from app.schemas.finance import PaymentInput, TariffInput
from app.schemas.learning import EnrollmentInput, FormatInput, StudentInput, UnitInput
from app.schemas.organization import RoomInput, SchoolInput, TeacherCreate
from app.schemas.schedule import JournalInput, LessonInput, NoteInput
from app.seed import create_admin
from app.services import organizations
from app.services.access import authorize_workspace
from app.services.accounts import logout, signup
from app.services.billing import BillingService
from app.services.billing_rules import month_start, months_after
from app.services.journal import JournalService
from app.services.learning import LearningService

DEMO_ZONE = ZoneInfo("Europe/Kyiv")


def credentials(first_name, last_name, handle):
    password = token_urlsafe(18)
    return Signup(
        first_name=first_name,
        last_name=last_name,
        email=f"{handle}@example.test",
        password=password,
        password_confirmation=password,
    )


def school(db, admin, name, teachers):
    workspace = organizations.create_school(db, admin, SchoolInput(name=name))
    scope = authorize_workspace(db, admin, workspace.id)
    branch = db.scalars(select(Branch).where(Branch.workspace_id == workspace.id)).one()
    room = organizations.create_room(
        db, scope, RoomInput(name="Аудиторія 101", branch_id=branch.id)
    )
    placements = {}
    for teacher in teachers:
        membership = organizations.add_teacher(
            db, scope, TeacherCreate(email=teacher.email, branch_ids={branch.id})
        )
        placements[teacher.id] = {"teacher_id": membership.id, "branch_id": branch.id}
    return scope, room, placements


def learner(service, name, *, minor=False, **placement):
    return service.update_student(
        StudentInput(
            first_name=name,
            last_name="Демо",
            birth_date=date(service.today.year - (12 if minor else 25), 6, 1),
            # Ofcom fictional drama number, used here solely as a demo contact.
            guardian_phone="+447700900123" if minor else None,
            level="A2" if minor else "B1",
            **placement,
        )
    )


def seed_learning(db, scope, room, first_teacher, second_teacher, today):
    current = month_start(today)
    previous = months_after(current, -1)
    learning = LearningService(db, scope)
    # Seed historical enrollment so completed lessons and prior-month reports agree.
    learning.today = previous
    learning.now = datetime.combine(previous, time(), DEMO_ZONE).astimezone(UTC)
    formats = {
        record.preset: record.id
        for record in db.scalars(
            select(LearningFormat).where(
                LearningFormat.workspace_id == scope.workspace.id
            )
        )
    }
    billing = BillingService(db, scope)
    for preset, mode, rate in (
        ("GROUP", "MONTHLY", "2000"),
        ("PAIR", "MONTHLY", "1500"),
        ("INDIVIDUAL", "PER_LESSON", "400"),
    ):
        billing.save_tariff(
            formats[preset],
            TariffInput(billing_mode=mode, rate=rate, effective_from=previous),
        )
    billing.save_tariff(
        formats["GROUP"],
        TariffInput(
            billing_mode="MONTHLY", rate="2200", effective_from=months_after(current)
        ),
    )
    learning.update_format(
        FormatInput(name="Розмовний клуб", capacity=6, billing_mode="MONTHLY")
    )
    group = learning.update_unit(
        UnitInput(name="Демо · Група B1", format_id=formats["GROUP"], **first_teacher)
    )
    pair = learning.update_unit(
        UnitInput(name="Демо · Пара A2", format_id=formats["PAIR"], **second_teacher)
    )
    names = ("Ада", "Богдан", "Віра", "Гліб", "Дана", "Еміль", "Жанна", "Зоряна")
    for name in names:
        pupil = learner(learning, name, **first_teacher)
        learning.assign(pupil.id, EnrollmentInput(unit_id=group.id))
        if name == "Ада":
            for period in (previous, current):
                billing.payment(
                    pupil.id,
                    period,
                    PaymentInput(
                        request_id=uuid4(),
                        amount="800",
                        paid_on=today,
                        comment="Демо · перший внесок",
                    ),
                )
            persist(db)
    for name in ("Ірина", "Лев"):
        pupil = learner(learning, name, minor=True, **second_teacher)
        learning.assign(pupil.id, EnrollmentInput(unit_id=pair.id))
    individual = learner(learning, "Марта", **first_teacher)
    learning.assign(individual.id, EnrollmentInput(format_id=formats["INDIVIDUAL"]))

    schedule = JournalService(db, scope)
    for offset, mark in enumerate(("PRESENT", "LATE", "ABSENT"), start=1):
        event = schedule.save(
            LessonInput(
                title="Демо · Індивідуальна практика",
                student_id=individual.id,
                day=previous + timedelta(days=offset),
                start_time=time(10),
                end_time=time(10, 45),
                mode="ONLINE",
                **first_teacher,
            )
        )
        event_id = event["id"]
        (participant,) = schedule.journal(event_id)["participants"]
        schedule.update_journal(
            event_id,
            JournalInput(
                completed=True,
                topic="Демо · Підготовка до діалогу",
                marks=[{"participant_id": participant["id"], "status": mark}],
            ),
        )
        if offset == 1:
            schedule.note(
                event_id,
                None,
                NoteInput(
                    participant_id=participant["id"], body="Демо · Повторити лексику."
                ),
            )

    # Start on the next weekday so today's clock cannot put suggestions in the past.
    day = today + timedelta(days=1)
    while day.weekday() >= 5:
        day += timedelta(days=1)
    schedule.save(
        LessonInput(
            title="Демо · Щотижнева група",
            unit_id=group.id,
            day=day,
            weekdays=[day.weekday()],
            start_time=time(14),
            end_time=time(15),
            mode="OFFLINE",
            room_id=room.id,
            **first_teacher,
        )
    )
    schedule.save(
        LessonInput(
            title="Демо · Заняття пари",
            unit_id=pair.id,
            day=day,
            start_time=time(14),
            end_time=time(15),
            mode="OFFLINE",
            room_id=room.id,
            confirm_conflicts=True,
            **second_teacher,
        )
    )
    return day


def seed_demo():
    admin_data = credentials("Демо", "Адміністратор", "demo-admin")
    teacher_data = (
        credentials("Олена", "Демо", "demo-olena"),
        credentials("Максим", "Демо", "demo-maksym"),
    )
    with engine.begin() as connection:
        # Service commits release savepoints. The outer transaction owns the seed.
        connection.execute(text("LOCK TABLE users IN SHARE ROW EXCLUSIVE MODE"))
        with SessionLocal(
            bind=connection, join_transaction_mode="create_savepoint"
        ) as db:
            if db.scalar(select(User.id).limit(1)) is not None:
                raise SystemExit(
                    "Demo seed requires an empty database. Use a new Compose project."
                )
            admin = create_admin(db, admin_data)
            teachers = []
            for data in teacher_data:
                user, token = signup(db, data, None)
                logout(db, token)
                teachers.append(user)
                private = db.scalars(
                    select(Workspace).where(Workspace.owner_id == user.id)
                ).one()
                learner(
                    LearningService(db, authorize_workspace(db, user, private.id)),
                    f"Особистий учень · {user.first_name}",
                )

            scope, room, assigned = school(db, admin, "Sova · Демо Центр", teachers)
            annex, _, annex_teachers = school(
                db, admin, "Sova · Демо Північ", teachers[:1]
            )
            learner(
                LearningService(db, annex), "Софія", **annex_teachers[teachers[0].id]
            )
            today = datetime.now(DEMO_ZONE).date()
            day = seed_learning(
                db,
                scope,
                room,
                assigned[teachers[0].id],
                assigned[teachers[1].id],
                today,
            )

    print(f"Демо готове. Конфлікт розкладу: {day:%Y-%m-%d}.")
    print(f"Місяць проведених занять: {months_after(month_start(today), -1):%Y-%m}.")
    for record in (admin_data, *teacher_data):
        print(f"{record.email}  {record.password}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed a fresh Sova HUB demo database.")
    parser.parse_args()
    seed_demo()
