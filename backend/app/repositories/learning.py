from datetime import date
from uuid import UUID

from sqlalchemy import and_, extract, func, or_, select
from sqlalchemy.orm import Session

from app.models.foundation import (
    Branch,
    BranchMembership,
    Role,
    Room,
    User,
    WorkspaceMembership,
)
from app.models.learning import (
    Enrollment,
    LearningFormat,
    Student,
    StudentStatusHistory,
    TeachingUnit,
)


def during(day: date):
    return and_(
        Enrollment.starts_on <= day,
        or_(Enrollment.ends_on.is_(None), Enrollment.ends_on > day),
    )


class LearningRepository:
    def __init__(self, db: Session, workspace_id: UUID):
        self.db = db
        self.workspace_id = workspace_id

    def records(self, model):
        return select(model).where(model.workspace_id == self.workspace_id)

    def get(self, model, record_id):
        return self.db.scalar(self.records(model).where(model.id == record_id))

    def teachers(self):
        return (
            select(WorkspaceMembership, User)
            .join(User, User.id == WorkspaceMembership.user_id)
            .where(
                WorkspaceMembership.workspace_id == self.workspace_id,
                WorkspaceMembership.role == Role.TEACHER,
            )
            .order_by(User.last_name, User.first_name, WorkspaceMembership.id)
        )

    def assignments(self, member_ids):
        result = {member_id: [] for member_id in member_ids}
        rows = self.db.execute(
            select(BranchMembership.membership_id, BranchMembership.branch_id)
            .join(Branch, Branch.id == BranchMembership.branch_id)
            .where(
                BranchMembership.workspace_id == self.workspace_id,
                BranchMembership.membership_id.in_(member_ids),
                Branch.active.is_(True),
            )
        )
        for member_id, branch_id in rows:
            result[member_id].append(branch_id)
        return result

    def choices(self, teacher_id, branch_ids):
        teachers = self.teachers()
        branches = self.records(Branch)
        rooms = self.records(Room)
        if branch_ids is not None:
            branches = branches.where(Branch.id.in_(branch_ids))
            rooms = rooms.where(
                or_(Room.branch_id.is_(None), Room.branch_id.in_(branch_ids))
            )
            # Shared-branch teachers are needed for calendar filters only.
            shared = select(BranchMembership.membership_id).where(
                BranchMembership.workspace_id == self.workspace_id,
                BranchMembership.branch_id.in_(branch_ids),
            )
            teachers = teachers.where(
                or_(
                    WorkspaceMembership.id == teacher_id,
                    WorkspaceMembership.id.in_(shared),
                )
            )
        rows = self.db.execute(teachers).all()
        assignments = self.assignments([member.id for member, _ in rows])
        return {
            "teachers": [
                {
                    "id": member.id,
                    "name": f"{user.first_name} {user.last_name}",
                    "active": member.active and user.active,
                    "branch_ids": [
                        b
                        for b in assignments[member.id]
                        if branch_ids is None or b in branch_ids
                    ],
                }
                for member, user in rows
            ],
            "branches": self.db.scalars(
                branches.order_by(Branch.name, Branch.id)
            ).all(),
            "rooms": self.db.scalars(rooms.order_by(Room.name, Room.id)).all(),
        }

    def enrollment(self, student_id, day):
        return self.db.scalar(
            self.records(Enrollment).where(
                Enrollment.student_id == student_id, during(day)
            )
        )

    def enrollment_history(self, student_id):
        return self.db.scalars(
            self.records(Enrollment)
            .where(Enrollment.student_id == student_id)
            .order_by(
                Enrollment.starts_on.desc(),
                Enrollment.ends_on.desc().nulls_first(),
                Enrollment.id,
            )
        ).all()

    def student_history(self, student_id):
        return self.db.scalars(
            self.records(StudentStatusHistory)
            .where(StudentStatusHistory.student_id == student_id)
            .order_by(StudentStatusHistory.changed_at.desc())
        ).all()

    def duplicate(self, name, birthday, exclude_id):
        return self.db.scalar(
            select(Student.id)
            .where(
                Student.workspace_id == self.workspace_id,
                Student.name_key == name,
                Student.birth_date == birthday,
                Student.id != exclude_id,
            )
            .limit(1)
        )

    def contact_match(self, student, owner):
        matches = []
        if student.email:
            matches.append(Student.email == student.email)
        if student.phone:
            matches.append(Student.phone == student.phone)
        if not matches:
            return False
        query = select(Student.id).where(
            Student.workspace_id == self.workspace_id,
            Student.id != student.id,
            or_(*matches),
        )
        if owner is not None:
            query = query.where(Student.teacher_id == owner)
        return self.db.scalar(query.limit(1)) is not None

    def students(self, owner, day, filters, offset, limit):
        query = (
            select(Student, Enrollment)
            .outerjoin(
                Enrollment,
                and_(
                    Enrollment.workspace_id == Student.workspace_id,
                    Enrollment.student_id == Student.id,
                    during(day),
                ),
            )
            .where(Student.workspace_id == self.workspace_id)
        )
        if owner:
            query = query.where(Student.teacher_id == owner)
        if filters.status != "ALL":
            query = query.where(
                Student.status != "ARCHIVED"
                if filters.status == "CURRENT"
                else Student.status == filters.status
            )
        for value, column in (
            (filters.level, Student.level),
            (filters.teacher_id, Student.teacher_id),
            (filters.branch_id, Student.branch_id),
            (filters.format_id, Enrollment.format_id),
            (filters.unit_id, Enrollment.unit_id),
        ):
            if value is not None:
                query = query.where(column == value)
        for token in filters.q.split():
            query = query.where(Student.name_key.contains(token, autoescape=True))
        if filters.grouping != "all":
            query = query.where(
                Enrollment.unit_id.is_not(None)
                if filters.grouping == "grouped"
                else Enrollment.unit_id.is_(None)
            )
        years = extract("year", func.age(day, Student.birth_date))
        if filters.min_age is not None:
            query = query.where(years >= filters.min_age)
        if filters.max_age is not None:
            query = query.where(years <= filters.max_age)
        sort = {
            "name": Student.name_key,
            "age": years,
            "level": Student.level,
            "created": Student.created_at,
        }[filters.sort]
        order = (
            sort.desc().nulls_last() if filters.descending else sort.asc().nulls_last()
        )
        return self.db.execute(
            query.order_by(order, Student.name_key, Student.id)
            .offset(offset)
            .limit(limit)
        ).all()

    def unit_members(self, unit_id, day):
        return self.db.scalars(
            select(Student)
            .join(Enrollment, Enrollment.student_id == Student.id)
            .where(
                Enrollment.workspace_id == self.workspace_id,
                Enrollment.unit_id == unit_id,
                during(day),
            )
            .order_by(Student.name_key, Student.id)
        ).all()

    def units(self, owner, day, filters, offset, limit):
        members = (
            select(func.count())
            .where(
                Enrollment.workspace_id == self.workspace_id,
                Enrollment.unit_id == TeachingUnit.id,
                during(day),
            )
            .correlate(TeachingUnit)
            .scalar_subquery()
        )
        query = (
            select(TeachingUnit, LearningFormat.capacity, members)
            .join(LearningFormat, LearningFormat.id == TeachingUnit.format_id)
            .where(TeachingUnit.workspace_id == self.workspace_id)
        )
        if owner:
            query = query.where(TeachingUnit.teacher_id == owner)
        for value, column in (
            (filters.teacher_id, TeachingUnit.teacher_id),
            (filters.branch_id, TeachingUnit.branch_id),
            (filters.format_id, TeachingUnit.format_id),
        ):
            if value is not None:
                query = query.where(column == value)
        if filters.q:
            query = query.where(
                func.lower(TeachingUnit.name).contains(
                    filters.q.lower(), autoescape=True
                )
            )
        if filters.state != "all":
            query = query.where(TeachingUnit.active.is_(filters.state == "active"))
        if filters.kind != "all":
            query = query.where(
                LearningFormat.capacity == 2
                if filters.kind == "pair"
                else LearningFormat.capacity > 2
            )
        return self.db.execute(
            query.order_by(TeachingUnit.name, TeachingUnit.id)
            .offset(offset)
            .limit(limit)
        ).all()

    def max_unit_size(self, format_id, day):
        counts = (
            select(func.count().label("size"))
            .where(
                Enrollment.workspace_id == self.workspace_id,
                Enrollment.format_id == format_id,
                Enrollment.unit_id.is_not(None),
                during(day),
            )
            .group_by(Enrollment.unit_id)
            .subquery()
        )
        return self.db.scalar(select(func.max(counts.c.size))) or 0

    def format_in_use(self, format_id):
        return (
            self.db.scalar(
                self.records(TeachingUnit)
                .where(
                    TeachingUnit.format_id == format_id, TeachingUnit.active.is_(True)
                )
                .limit(1)
            )
            is not None
        )

    def format_named(self, name, exclude_id):
        return self.db.scalar(
            self.records(LearningFormat)
            .where(
                func.lower(LearningFormat.name) == name.lower(),
                LearningFormat.id != exclude_id,
            )
            .limit(1)
        )

    def active_unit_enrollments(self, unit_id, day):
        return self.db.scalars(
            self.records(Enrollment).where(Enrollment.unit_id == unit_id, during(day))
        ).all()
