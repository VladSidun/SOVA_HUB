from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from app.core.errors import AppError
from app.db.transactions import persist
from app.models.finance import Charge, MonthlyStatement, Payment, TariffVersion
from app.models.learning import LearningFormat, Student, TeachingUnit
from app.repositories.finance import FinanceRepository, grouped
from app.services.billing_rules import (
    MonthlyStrategy,
    PerLessonStrategy,
    Placement,
    aggregate,
    month_start,
    months_after,
    totals,
)
from app.services.learning import LearningService, name_key


@dataclass
class Candidate:
    placement: Placement
    service_on: date
    tariff: TariffVersion
    occurrence_id: UUID | None = None


def fields(row, names):
    return {key: getattr(row, key) for key in names.split()}


class BillingService(LearningService):
    def __init__(self, db, scope):
        super().__init__(db, scope)
        self.repo = FinanceRepository(db, self.workspace.id)
        self.zone = ZoneInfo(self.workspace.timezone)

    def tariffs(self, format_id):
        self.format(format_id)
        return [
            fields(row, "id rate billing_mode effective_from")
            for row in self.repo.tariffs(format_id)
        ]

    def format(self, format_id):
        fmt = self.repo.get(LearningFormat, format_id)
        if fmt is None:
            raise AppError(404, "format_unavailable")
        return fmt

    def save_tariff(self, format_id, data, tariff_id=None, *, commit=True):
        self.scope.room_manager()
        fmt = self.format(format_id)
        tariffs = self.repo.tariffs(fmt.id)
        record = self.future_tariff(tariffs, tariff_id) if tariff_id else None
        if (tariffs or record) and data.effective_from <= self.today:
            boundary = (
                month_start(self.today)
                if data.billing_mode == "MONTHLY"
                else self.today
            )
            if data.effective_from != boundary or any(
                t.effective_from <= self.today for t in tariffs
            ):
                raise AppError(409, "tariff_future_only")
        if any(
            t.effective_from == data.effective_from and t.id != tariff_id
            for t in tariffs
        ):
            raise AppError(409, "tariff_date_taken")
        if record is None:
            record = TariffVersion(workspace_id=self.workspace.id, format_id=fmt.id)
            self.db.add(record)
        for key, value in data.model_dump().items():
            setattr(record, key, value)
        persist(self.db, commit=commit)
        return fields(record, "id rate billing_mode effective_from")

    def future_tariff(self, tariffs, tariff_id):
        row = next((item for item in tariffs if item.id == tariff_id), None)
        if row is None:
            raise AppError(404, "tariff_unavailable")
        if row.effective_from <= self.today or self.repo.tariff_in_use(row.id):
            raise AppError(409, "tariff_future_only")
        return row

    def delete_tariff(self, format_id, tariff_id):
        self.scope.room_manager()
        self.format(format_id)
        self.db.delete(self.future_tariff(self.repo.tariffs(format_id), tariff_id))
        persist(self.db)

    def snapshots(
        self, months, *, owner=None, student_id=None, student_ids=None, search=""
    ):
        students = self.repo.students_for_billing(owner, student_id, name_key(search))
        if student_ids is not None:
            students = [row for row in students if row.id in student_ids]
        if not students:
            return []
        ids = [row.id for row in students]
        first, end = months[0], months_after(months[-1])
        start_at = datetime.combine(first, time(), self.zone)
        end_at = datetime.combine(end, time(), self.zone)
        history = self.repo.status_history(ids, end_at)
        enrollments = self.repo.enrollments_for(ids, start_at, end_at)
        tariffs = grouped(self.repo.tariffs(), lambda row: row.format_id)
        formats = {
            row.id: row for row in self.db.scalars(self.repo.records(LearningFormat))
        }
        units = {
            row.id: row.name for row in self.db.scalars(self.repo.records(TeachingUnit))
        }
        direct = next(
            (row.id for row in formats.values() if row.preset == "INDIVIDUAL"), None
        )
        lessons = grouped(
            self.repo.completed_lessons(ids, start_at, end_at),
            lambda row: (
                row[1].student_id,
                month_start(row[0].starts_at.astimezone(self.zone).date()),
            ),
        )
        statements = self.repo.statements(ids, first, end)
        statement_ids = [row.id for row in statements.values()]
        charges = self.repo.entries(Charge, statement_ids)
        payments = self.repo.entries(Payment, statement_ids)

        def tariff_at(format_id, day):
            return next(
                (row for row in tariffs[format_id] if row.effective_from <= day), None
            )

        results = []
        for student in students:
            for month in months:
                statement = statements.get((student.id, month))
                entries = charges[statement.id] if statement else []
                transactions = payments[statement.id] if statement else []
                period_lessons = lessons[student.id, month]
                active = MonthlyStrategy.first_active(
                    enrollments[student.id],
                    history[student.id],
                    month,
                    months_after(month),
                    self.zone,
                )
                primary = active[0] if active else None
                missing, eligible, candidates = [], [], []
                per_lesson = False
                existing_monthly = next(
                    (row for row in entries if row.kind == "MONTHLY"), None
                )
                if primary and month <= self.today:
                    eligible.append(primary)
                    rate = tariff_at(primary.format_id, month)
                    fmt = formats[primary.format_id]
                    mode = rate.billing_mode if rate else fmt.billing_mode
                    per_lesson = mode == "PER_LESSON"
                    if per_lesson:
                        rate_exists = tariff_at(
                            primary.format_id,
                            min(self.today, months_after(month) - timedelta(days=1)),
                        )
                    else:
                        rate_exists = rate
                    if mode == "MONTHLY" and rate and not existing_monthly:
                        candidates.append(Candidate(primary, active[1], rate))
                    if rate_exists is None and not existing_monthly:
                        missing.append(primary)
                attended = set()
                for event, participant, format_id, mark in period_lessons:
                    if not PerLessonStrategy.attended(event, mark, self.now):
                        continue
                    attended.add(event.id)
                    day = event.starts_at.astimezone(self.zone).date()
                    placement = Placement(
                        event.teacher_id,
                        event.branch_id,
                        format_id or direct,
                        event.unit_id,
                    )
                    rate = tariff_at(placement.format_id, day)
                    mode = (
                        rate.billing_mode
                        if rate
                        else formats[placement.format_id].billing_mode
                    )
                    if mode != "PER_LESSON":
                        continue
                    eligible.append(placement)
                    if rate is None:
                        missing.append(placement)
                    else:
                        candidates.append(Candidate(placement, day, rate, event.id))
                if candidates and statement is None:
                    statement = self.new_statement(student.id, month)
                entries = self.reconcile(statement, entries, candidates, attended)
                past_placement = next(
                    (Placement.from_entry(row) for row in entries + transactions), None
                )
                if not primary and history[student.id]:
                    state = history[student.id][-1]
                    before_end = [
                        row
                        for row in history[student.id]
                        if row.changed_at
                        < datetime.combine(months_after(month), time(), self.zone)
                    ]
                    if before_end:
                        state = before_end[-1]
                        primary = Placement(
                            state.teacher_id, state.branch_id, None, None
                        )
                default = Placement(student.teacher_id, student.branch_id, None, None)
                suggested = past_placement or primary or default
                results.append(
                    dict(
                        student=student,
                        month=month,
                        primary=suggested,
                        missing=missing,
                        per_lesson=per_lesson,
                        eligible=eligible,
                        charges=entries,
                        payments=transactions,
                        statement=statement,
                        formats=formats,
                        units=units,
                        exists=bool(statement or active or period_lessons or primary),
                    )
                )
        return results

    def new_statement(self, student_id, month):
        statement = MonthlyStatement(
            id=uuid4(),
            workspace_id=self.workspace.id,
            student_id=student_id,
            period=month,
        )
        self.db.add(statement)
        self.db.flush()
        return statement

    def reconcile(self, statement, entries, candidates, attended):
        previous = {
            row.occurrence_id: row for row in entries if row.kind != "ADJUSTMENT"
        }
        for item in candidates:
            if item.occurrence_id in previous:
                continue
            row = Charge(
                id=uuid4(),
                workspace_id=self.workspace.id,
                statement_id=statement.id,
                **asdict(item.placement),
                author_id=self.member.user_id,
                created_at=self.now,
                amount=item.tariff.rate,
                kind=item.tariff.billing_mode,
                tariff_id=item.tariff.id,
                occurrence_id=item.occurrence_id,
                service_on=item.service_on,
                active=True,
                changes=[],
                reason="",
            )
            self.db.add(row)
            entries.append(row)
        for occurrence_id, row in previous.items():
            active = occurrence_id is None or occurrence_id in attended
            if row.active != active:
                row.active = active
                row.changes = [
                    *row.changes,
                    {"active": active, "at": self.now.isoformat()},
                ]
        return entries

    def view(self, snapshot, filters=None, *, detail=False):
        student = snapshot["student"]
        owner = self.owner or (filters.teacher_id if filters else None)

        def visible(p):
            return (owner is None or p.teacher_id == owner) and (
                filters is None
                or all(
                    getattr(filters, name) in (None, getattr(p, name))
                    for name in ("branch_id", "format_id", "unit_id")
                )
            )

        charges = [row for row in snapshot["charges"] if visible(row)]
        payments = [row for row in snapshot["payments"] if visible(row)]
        contexts = [Placement.from_entry(row) for row in charges + payments]
        contexts += [row for row in snapshot["eligible"] if visible(row)]
        primary = snapshot["primary"]
        if visible(primary):
            contexts.append(primary)
        if not contexts and not detail:
            return None
        placement = (
            contexts[0]
            if contexts
            else Placement(student.teacher_id, student.branch_id, None, None)
        )
        missing = any(visible(p) for p in snapshot["missing"])
        fmt = snapshot["formats"].get(placement.format_id)
        row = dict(
            student_id=student.id,
            name=" ".join(
                filter(
                    None, (student.last_name, student.first_name, student.middle_name)
                )
            ),
            period=snapshot["month"],
            **asdict(placement),
            format=fmt.name if fmt else None,
            preset=fmt.preset if fmt else None,
            unit=snapshot["units"].get(placement.unit_id),
            **totals(
                charges, payments, missing, bool(contexts) and snapshot["per_lesson"]
            ),
        )
        if filters and filters.status and filters.status != row["status"]:
            return None
        if detail:
            row["charges"] = [
                fields(
                    item,
                    "id amount kind tariff_id service_on reason active changes created_at",
                )
                for item in charges
            ]
            row["payments"] = [
                fields(
                    item,
                    "id amount paid_on comment created_at voided_at void_reason replaces_id",
                )
                for item in payments
            ]
        return row

    def rows(self, months, filters):
        if self.owner and filters.teacher_id and filters.teacher_id != self.owner:
            raise AppError(403, "permission_denied")
        return [
            row
            for snapshot in self.snapshots(months, owner=self.owner, search=filters.q)
            if snapshot["exists"] and (row := self.view(snapshot, filters))
        ]

    def directory(self, filters, page, yearly):
        months = [
            date(filters.year, month, 1)
            for month in (range(1, 13) if yearly else [filters.month])
        ]
        rows = self.rows(months, filters)
        summaries = aggregate(rows)
        if yearly:
            matrix = {}
            for row in rows:
                entry = matrix.setdefault(
                    row["student_id"],
                    dict(student_id=row["student_id"], name=row["name"], cells={}),
                )
                entry["cells"][row["period"].month] = row
            rows = list(matrix.values())
        return dict(
            items=rows[page.offset : page.offset + page.limit],
            has_more=len(rows) > page.offset + page.limit,
            totals=summaries,
        )

    def student_month(self, student_id, month):
        self.owned(Student, student_id, "student_unavailable")
        return self.snapshots([month], student_id=student_id)[0]

    def mutation_context(self, student_id, month):
        snapshot = self.student_month(student_id, month)
        statement = snapshot["statement"] or self.new_statement(student_id, month)
        row = self.view(snapshot, detail=True)
        return statement, Placement(
            **{key: row[key] for key in Placement.__dataclass_fields__}
        )

    def payment(self, student_id, month, data, replaces_id=None):
        statement, placement = self.mutation_context(student_id, month)
        existing = self.repo.by_request(Payment, data.request_id)
        if existing:
            if self.owner and existing.teacher_id != self.owner:
                raise AppError(409, "finance_request_conflict")
            if (
                existing.statement_id,
                existing.amount,
                existing.paid_on,
                existing.comment,
                existing.replaces_id,
            ) != (
                statement.id,
                data.amount,
                data.paid_on,
                data.comment,
                replaces_id,
            ) or (
                replaces_id
                and self.repo.payment(replaces_id, student_id, month).void_reason
                != data.reason
            ):
                raise AppError(409, "finance_request_conflict")
            return existing.id
        if data.paid_on > self.today:
            raise AppError(
                422, "payment_future_date", {"paid_on": "payment_future_date"}
            )
        if replaces_id:
            old = self.owned_payment(replaces_id, student_id, month)
            self.mark_void(old, data.reason)
            placement = Placement.from_entry(old)
        row = Payment(
            id=uuid4(),
            workspace_id=self.workspace.id,
            statement_id=statement.id,
            **asdict(placement),
            author_id=self.member.user_id,
            created_at=self.now,
            amount=data.amount,
            paid_on=data.paid_on,
            comment=data.comment,
            request_id=data.request_id,
            replaces_id=replaces_id,
        )
        self.db.add(row)
        return row.id

    def owned_payment(self, payment_id, student_id, month):
        self.owned(Student, student_id, "student_unavailable")
        row = self.repo.payment(payment_id, student_id, month)
        if row is None or (self.owner and row.teacher_id != self.owner):
            raise AppError(404, "payment_unavailable")
        return row

    def mark_void(self, payment, reason):
        if payment.voided_at:
            raise AppError(409, "payment_already_void")
        payment.voided_at = self.now
        payment.voided_by = self.member.user_id
        payment.void_reason = reason

    def void_payment(self, payment_id, student_id, month, data):
        row = self.owned_payment(payment_id, student_id, month)
        if row.voided_at is None or row.void_reason != data.reason:
            self.mark_void(row, data.reason)

    def adjust(self, student_id, month, data):
        self.scope.room_manager()
        if not data.amount:
            raise AppError(422, "adjustment_nonzero")
        statement, placement = self.mutation_context(student_id, month)
        existing = self.repo.by_request(Charge, data.request_id)
        if existing:
            if (existing.statement_id, existing.amount, existing.reason) != (
                statement.id,
                data.amount,
                data.reason,
            ):
                raise AppError(409, "finance_request_conflict")
            return existing.id
        row = Charge(
            id=uuid4(),
            workspace_id=self.workspace.id,
            statement_id=statement.id,
            **asdict(placement),
            author_id=self.member.user_id,
            created_at=self.now,
            amount=data.amount,
            kind="ADJUSTMENT",
            service_on=self.today,
            reason=data.reason,
            request_id=data.request_id,
        )
        self.db.add(row)
        return row.id
