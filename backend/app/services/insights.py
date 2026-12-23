from collections import Counter
from datetime import date, datetime, time, timedelta

from app.db.transactions import persist
from app.models.learning import LearningFormat, TeachingUnit
from app.models.schedule import LessonStatus
from app.repositories.organizations import Organizations
from app.services.access import authorize_workspace, require_admin
from app.services.billing import BillingService
from app.services.billing_rules import aggregate, months_after
from app.services.schedule import ScheduleService
from app.services.schedule_rules import CHECK_DAYS


class InsightsService:
    def __init__(self, db, user):
        self.db, self.user = db, user

    def year(self, workspace_id, filters):
        months = [date(filters.year, month, 1) for month in range(1, 13)]
        workspace_ids = [workspace_id] if workspace_id else self.school_ids()
        combined = {
            month: dict(rows=[], counts=Counter(), marks=Counter(), observed=False)
            for month in months
        }
        for item in workspace_ids:
            scope = authorize_workspace(self.db, self.user, item, lock=True)
            billing = BillingService(self.db, scope)
            for row in billing.rows(months, filters):
                combined[row["period"]]["rows"].append(row)
            self.learning(scope, months, filters, combined)
            persist(self.db)
        return [
            dict(
                period=month,
                **aggregate(result["rows"]),
                attendance=self.attendance(result["marks"]),
                active_students=result["counts"]["active_students"]
                if result["observed"]
                else None,
                active_pairs=result["counts"]["active_pairs"]
                if result["observed"]
                else None,
                active_groups=result["counts"]["active_groups"]
                if result["observed"]
                else None,
                planned=result["counts"]["planned"],
                completed=result["counts"]["completed"],
                planned_hours=round(result["counts"]["planned_seconds"] / 3600, 2),
                completed_hours=round(result["counts"]["completed_seconds"] / 3600, 2),
                has_finance=any(
                    row["expected"]
                    or row["received"]
                    or row["status"] == "MISSING_TARIFF"
                    for row in result["rows"]
                ),
            )
            for month, result in combined.items()
        ]

    @staticmethod
    def attendance(marks):
        attended = marks["PRESENT"] + marks["LATE"]
        total = attended + marks["ABSENT"]
        return round(attended * 100 / total, 1) if total else None

    def school_ids(self):
        require_admin(self.user)
        return sorted(
            workspace.id for workspace, _ in Organizations(self.db).options(self.user)
        )

    def learning(self, scope, months, filters, combined):
        schedule = ScheduleService(self.db, scope)
        repo = schedule.repo
        owner = schedule.owner or filters.teacher_id
        first, end = months[0], months_after(months[-1])
        start_at = datetime.combine(first, time(), schedule.zone)
        end_at = datetime.combine(end, time(), schedule.zone)
        horizon = min(
            end - timedelta(days=1), schedule.today + timedelta(days=CHECK_DAYS - 1)
        )
        if first <= horizon:
            schedule.materialize(first, horizon)
        events = repo.occurrences(start_at, end_at)
        units = {row.id: row for row in self.db.scalars(repo.records(TeachingUnit))}
        formats = {row.id: row for row in self.db.scalars(repo.records(LearningFormat))}
        individual = next(
            (row.id for row in formats.values() if row.preset == "INDIVIDUAL"), None
        )
        billing_repo = BillingService(self.db, scope).repo
        students = billing_repo.students_for_billing(None, None, "")
        ids = [row.id for row in students]
        history = billing_repo.status_history(ids, end_at)
        enrollments = billing_repo.enrollments_for(ids, start_at, end_at)
        marks = billing_repo.completed_lessons(ids, start_at, end_at)
        ids_by_event = {}
        for event, _, format_id, mark in marks:
            if filters.format_id and (format_id or individual) != filters.format_id:
                continue
            ids_by_event.setdefault(event.id, Counter())[mark] += 1

        def matches(teacher_id, branch_id, format_id):
            return (
                owner in (None, teacher_id)
                and filters.branch_id in (None, branch_id)
                and filters.format_id in (None, format_id)
            )

        for month in months:
            if month > schedule.today:
                continue
            last = datetime.combine(months_after(month), time(), schedule.zone)
            if not any(
                records and records[0].changed_at < last for records in history.values()
            ) and not (
                month.year == schedule.today.year
                and month.month == schedule.today.month
            ):
                continue
            result = combined[month]
            result["observed"] = True
            active_units = set()
            for student in students:
                state = next(
                    (
                        item
                        for item in reversed(history[student.id])
                        if item.changed_at < last
                    ),
                    None,
                )
                if state is None or state.status != "ACTIVE":
                    continue
                record = next(
                    (
                        item
                        for item in reversed(enrollments[student.id])
                        if item.opened_at < last
                        and (item.closed_at is None or item.closed_at >= last)
                    ),
                    None,
                )
                if matches(
                    state.teacher_id,
                    state.branch_id,
                    record.format_id if record else None,
                ):
                    result["counts"]["active_students"] += 1
                    if record and record.unit_id:
                        active_units.add(record.unit_id)
            if (
                month.year == schedule.today.year
                and month.month == schedule.today.month
            ):
                active_units = {
                    unit.id
                    for unit in units.values()
                    if unit.active
                    and matches(unit.teacher_id, unit.branch_id, unit.format_id)
                }
            pairs = sum(
                formats[units[unit_id].format_id].capacity == 2
                for unit_id in active_units
            )
            result["counts"]["active_pairs"] += pairs
            result["counts"]["active_groups"] += len(active_units) - pairs

        for event in events:
            event_day = event.starts_at.astimezone(schedule.zone).date()
            month = event_day.replace(day=1)
            unit_format = (
                units[event.unit_id].format_id if event.unit_id else individual
            )
            if month not in combined or event.status not in (
                LessonStatus.PLANNED,
                LessonStatus.COMPLETED,
            ):
                continue
            completed = event.status == LessonStatus.COMPLETED
            if not matches(event.teacher_id, event.branch_id, unit_format) and not (
                completed
                and event.id in ids_by_event
                and owner in (None, event.teacher_id)
                and filters.branch_id in (None, event.branch_id)
            ):
                continue
            result = combined[month]
            key = "completed" if completed else "planned"
            result["counts"][key] += 1
            result["counts"][key + "_seconds"] += (
                event.ends_at - event.starts_at
            ).total_seconds()
            if completed:
                result["marks"].update(ids_by_event.get(event.id, {}))
