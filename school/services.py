"""Sèvis kontwole lekòl la.

Tout fonksyon sa yo se YO sèlman ki gen dwa manyipe done.
GAYB AI pa janm ekri SQL dirèkteman: li rele fonksyon sa yo,
e chak youn verifye pèmisyon itilizatè a anvan li aji.
"""

from decimal import Decimal

from django.db.models import Avg, Count, Q, Sum
from django.utils import timezone

from .models import AcademicYear, Attendance, Classroom, Grade, SchoolFee, Student, Subject, User


# ---------- Ane akademik ----------

def current_year():
    y = AcademicYear.objects.filter(is_current=True).first()
    if not y:
        y = AcademicYear.objects.order_by("-id").first()
    return y


def get_or_create_year(name, is_current=False):
    y, _ = AcademicYear.objects.get_or_create(name=name)
    if is_current:
        AcademicYear.objects.update(is_current=False)
        y.is_current = True
        y.save()
    return y


# ---------- Estatistik ----------

def school_stats():
    y = current_year()
    qs = Student.objects.filter(is_active=True)
    if y:
        qs = qs.filter(academic_year=y)
    return {
        "students": qs.count(),
        "girls": qs.filter(gender="F").count(),
        "boys": qs.filter(gender="M").count(),
        "teachers": User.objects.filter(role="professeur").count(),
        "classes": Classroom.objects.filter(academic_year=y).count() if y else 0,
    }


def class_performance(classroom, period=None):
    qs = Grade.objects.filter(student__classroom=classroom)
    if period:
        qs = qs.filter(period=period)
    return qs.aggregate(average=Avg("score"), count=Count("id"))


# ---------- Elèv ----------

def search_students(term="", classroom_id=None):
    qs = Student.objects.all()
    if term:
        qs = qs.filter(
            Q(first_name__icontains=term) | Q(last_name__icontains=term) | Q(matricule__icontains=term)
        )
    if classroom_id:
        qs = qs.filter(classroom_id=classroom_id)
    return qs


def create_student(actor, data):
    """Kreye yon elèv. `actor` se itilizatè ki fè demann lan."""
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa enskri elèv.")
    required = ["first_name", "last_name", "gender"]
    for f in required:
        if not data.get(f):
            raise ValueError(f"Champ ki manke: {f}")
    return Student.objects.create(
        first_name=data["first_name"].strip(),
        last_name=data["last_name"].strip(),
        gender=data["gender"].upper()[0],
        birth_date=data.get("birth_date") or None,
        parent_name=data.get("parent_name", ""),
        parent_phone=data.get("parent_phone", ""),
        classroom_id=data.get("classroom_id"),
        academic_year=current_year(),
    )


def update_student(actor, student_id, updates):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa modifye fich elèv.")
    s = Student.objects.filter(id=student_id).first()
    if not s:
        raise LookupError("Elèv pa jwenn.")
    allowed = {"first_name", "last_name", "parent_name", "parent_phone", "classroom_id", "is_active"}
    for k, v in updates.items():
        if k in allowed:
            setattr(s, k, v)
    s.save()
    return s


# ---------- Pwofesè ----------

def create_teacher(actor, username, first_name, last_name, specialty=""):
    if not actor.can_manage_users():
        raise PermissionError("Sèl Admin oswa Super Admin ka kreye kont pwofesè.")
    user = User.objects.create_user(
        username=username,
        first_name=first_name,
        last_name=last_name,
        role="professeur",
        password=User.objects.make_random_password(),
    )
    from .models import Teacher
    t = Teacher.objects.create(user=user, specialty=specialty)
    return {"user_id": user.id, "teacher_id": t.id, "username": username}


def assign_teacher_to_class(actor, teacher_id, classroom_id):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa fè afektasyon pwofesè.")
    c = Classroom.objects.filter(id=classroom_id).first()
    if not c:
        raise LookupError("Klas pa jwenn.")
    c.main_teacher_id = teacher_id
    c.save()
    return c


# ---------- Matyè / Klas ----------

def create_subject(actor, name, code, coefficient=1):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa ajoute matyè.")
    s, _ = Subject.objects.get_or_create(name=name, code=code, defaults={"coefficient": coefficient})
    return s


def create_classroom(actor, name, level, year_name=None):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa kreye klas.")
    y = get_or_create_year(year_name) if year_name else current_year()
    if not y:
        raise ValueError("Pa gen ane akademik. Kreye youn anvan.")
    c, _ = Classroom.objects.get_or_create(name=name, level=level, academic_year=y)
    return c


# ---------- Nòt / Mwayèn ----------

def student_average(student, period=None):
    qs = student.grades.all()
    if period:
        qs = qs.filter(period=period)
    agg = qs.aggregate(avg=Avg("score"))
    return {"average": agg["avg"], "grade_count": qs.count()}


def save_grade(actor, student_id, subject_id, period, score):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa antre nòt.")
    if not (0 <= float(score) <= 100):
        raise ValueError("Nòt dwe ant 0 ak 100.")
    g, created = Grade.objects.update_or_create(
        student_id=student_id, subject_id=subject_id, period=period,
        defaults={"score": Decimal(str(score)), "created_by": actor},
    )
    return {"grade_id": g.id, "created": created}


# ---------- Absans ----------

def repeated_absences(min_count=3):
    return (
        Attendance.objects.filter(kind="absence")
        .values("student_id", "student__first_name", "student__last_name", "student__matricule")
        .annotate(total=Count("id"))
        .filter(total__gte=min_count)
        .order_by("-total")
    )


# ---------- Finans ----------

def finance_summary():
    totals = SchoolFee.objects.aggregate(d=Sum("amount_due"), p=Sum("amount_paid"))
    unpaid = SchoolFee.objects.filter(balance__gt=0).count()
    return {
        "total_due": totals["d"],
        "total_paid": totals["p"],
        "outstanding": (totals["d"] or 0) - (totals["p"] or 0),
        "unpaid_records": unpaid,
    }


def students_with_debt():
    return SchoolFee.objects.filter(balance__gt=0).select_related("student")


