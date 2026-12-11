"""Sèvis kontwole lekòl la.

Tout fonksyon sa yo se YO sèlman ki gen dwa manyipe done.
GAYB AI pa janm ekri SQL dirèkteman: li rele fonksyon sa yo,
e chak youn verifye pèmisyon itilizatè a anvan li aji.
"""

from datetime import date as date_cls

from decimal import Decimal, InvalidOperation

from django.db.models import Avg, Count, Q, Sum

from .models import AcademicYear, Attendance, Classroom, Grade, SchoolFee, Student, Subject, Teacher, User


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


def _to_int(value, label):
    try:
        return int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{label} dwe yon nonb antye, ou te bay: {value!r}")


def _to_decimal(value, label):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"{label} dwe yon nonb, ou te bay: {value!r}")


def update_student(actor, student_id, updates):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa modifye fich elèv.")
    s = Student.objects.filter(id=student_id).first()
    if not s:
        raise LookupError("Elèv pa jwenn.")
    allowed = {"first_name", "last_name", "parent_name", "parent_phone", "classroom_id", "is_active"}
    clean = {}
    for k, v in updates.items():
        if k not in allowed:
            continue
        if k == "classroom_id":
            cid = _to_int(v, "classroom_id")
            if not Classroom.objects.filter(id=cid).exists():
                raise LookupError(f"Klas #{cid} pa egziste.")
            clean[k] = cid
        elif k == "is_active":
            clean[k] = bool(v)
        else:
            if not isinstance(v, str):
                raise ValueError(f"{k} dwe se tèks.")
            clean[k] = v.strip()
    for k, v in clean.items():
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
    t = Teacher.objects.create(user=user, specialty=specialty)
    return {"user_id": user.id, "teacher_id": t.id, "username": username}


def assign_teacher_to_class(actor, teacher_id, classroom_id):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa fè afektasyon pwofesè.")
    tid = _to_int(teacher_id, "teacher_id")
    cid = _to_int(classroom_id, "classroom_id")
    teacher = Teacher.objects.select_related("user").filter(id=tid).first()
    if not teacher:
        raise LookupError(f"Pwofesè #{tid} pa egziste.")
    c = Classroom.objects.filter(id=cid).first()
    if not c:
        raise LookupError(f"Klas #{cid} pa egziste.")
    c.main_teacher = teacher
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
    sid = _to_int(student_id, "student_id")
    subid = _to_int(subject_id, "subject_id")
    if period not in ("T1", "T2", "T3"):
        raise ValueError("Peryòd dwe se T1, T2 oswa T3.")
    if not Student.objects.filter(id=sid).exists():
        raise LookupError(f"Elève #{sid} pa egziste.")
    if not Subject.objects.filter(id=subid).exists():
        raise LookupError(f"Matière #{subid} pa egziste.")
    score_d = _to_decimal(score, "nòt la")
    if not (0 <= score_d <= 100):
        raise ValueError("Nòt dwe ant 0 ak 100.")
    g, created = Grade.objects.update_or_create(
        student_id=sid, subject_id=subid, period=period,
        defaults={"score": score_d, "created_by": actor},
    )
    return {"grade_id": g.id, "created": created}


# ---------- Absans ----------

def save_attendance(actor, student_id, day, kind, justified=False, note=""):
    if not actor.can_manage_school():
        raise PermissionError("Ou pa gen dwa make absans.")
    sid = _to_int(student_id, "student_id")
    if kind not in ("absence", "retard"):
        raise ValueError("Tip dwe se 'absence' oswa 'retard'.")
    if not Student.objects.filter(id=sid).exists():
        raise LookupError(f"Elève #{sid} pa egziste.")
    if isinstance(day, str):
        try:
            day = date_cls.fromisoformat(day)
        except ValueError:
            raise ValueError("Dat dwe fòm AAAA-MM-JJ.")
    a = Attendance.objects.create(
        student_id=sid, date=day, kind=kind, justified=bool(justified), note=str(note)[:200])
    return {"attendance_id": a.id, "student": sid, "date": str(a.date), "kind": a.kind}


def repeated_absences(min_count=3):
    return (
        Attendance.objects.filter(kind="absence")
        .values("student_id", "student__first_name", "student__last_name", "student__matricule")
        .annotate(total=Count("id"))
        .filter(total__gte=min_count)
        .order_by("-total")
    )


# ---------- Finans ----------

def create_fee(actor, student_id, label, amount_due, due_date=None):
    if not actor.can_manage_finance():
        raise PermissionError("Sèl Admin oswa Directeur ka kreye frè lekòl.")
    sid = _to_int(student_id, "student_id")
    if not Student.objects.filter(id=sid).exists():
        raise LookupError(f"Elève #{sid} pa egziste.")
    amount = _to_decimal(amount_due, "montan an")
    if amount <= 0:
        raise ValueError("Montan an dwe pi gwo pase 0.")
    f = SchoolFee.objects.create(
        student_id=sid, label=str(label)[:100], amount_due=amount, due_date=due_date)
    return f


def record_payment(actor, fee_id, amount):
    """Anrejistre yon peman sou yon frè lekòl. Separe pou odit klè."""
    if not actor.can_manage_finance():
        raise PermissionError("Sèl Admin oswa Directeur ka anrejistre peman.")
    fid = _to_int(fee_id, "fee_id")
    amount = _to_decimal(amount, "montan an")
    if amount <= 0:
        raise ValueError("Montan an dwe pi gwo pase 0.")
    f = SchoolFee.objects.select_related("student").filter(id=fid).first()
    if not f:
        raise LookupError(f"Frè #{fid} pa egziste.")
    if f.amount_paid + amount > f.amount_due:
        raise ValueError(
            f"Peman an depase balans lan ({f.balance} HTG ki rete).")
    f.amount_paid += amount
    f.save()
    return {"fee_id": f.id, "student": f.student.full_name,
            "paid": str(f.amount_paid), "balance": str(f.balance),
            "is_paid": f.is_paid}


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
