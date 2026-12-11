from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from . import services as svc
from .models import Classroom, SchoolFee, Subject

# Wòl ki pa gen dwa wè lis elèv (done timoun: pwoteje)
BLOCKED_CHILD_ROLES = ("eleve", "parent")


def _school_user(request):
    """Retounen (user, None) si ou gen dwa jere lekòl la, sinon (None, repons 403)."""
    if not request.user.can_manage_school():
        return None, JsonResponse({"error": "Ou pa gen dwa aksè modil jesyon an."}, status=403)
    return request.user, None


@login_required
def index(request):
    """Paj dashboard + chat GAYB AI."""
    return render(request, "index.html")


@login_required
def gestion(request):
    """Paj jesyon: Nòt, Absans, Peman."""
    return render(request, "gestion.html")


# ---------- API lekòl (JSON) ----------

@login_required
def api_classes(request):
    return JsonResponse({"classes": list(
        Classroom.objects.filter(academic_year=svc.current_year()).values("id", "name", "level"))})


@login_required
def api_subjects(request):
    return JsonResponse({"subjects": list(Subject.objects.values("id", "name", "code"))})


@login_required
def api_students(request):
    """Lis elèv — done timoun: paran ak elèv pa gen dwa wè l (menm règ zouti yo)."""
    if getattr(request.user, "role", "") in BLOCKED_CHILD_ROLES:
        return JsonResponse(
            {"error": "Ou pa gen otorizasyon pou wè lis elèv yo (done timoun pwoteje)."}, status=403)
    classroom_id = request.GET.get("classroom")
    qs = svc.search_students(request.GET.get("q", ""), classroom_id)
    return JsonResponse({"students": list(qs.values("id", "matricule", "first_name", "last_name", "classroom_id"))})


@login_required
def api_fees(request):
    user, err = _school_user(request)
    if err:
        return err
    qs = SchoolFee.objects.select_related("student").order_by("-id")[:100]
    return JsonResponse({"fees": [
        {"id": f.id, "student": f.student.full_name, "label": f.label,
         "due": str(f.amount_due), "paid": str(f.amount_paid), "balance": str(f.balance)}
        for f in qs
    ]})


@require_POST
def api_save_grade(request):
    """CSRF pwoteje (pa gen csrf_exempt): navigatè a voye X-CSRFToken."""
    import json
    user, err = _school_user(request)
    if err:
        return err
    d = json.loads(request.body or b"{}")
    result = svc.save_grade(user, d.get("student_id"), d.get("subject_id"),
                            d.get("period"), d.get("score"))
    return JsonResponse({"ok": True, "result": result})


@require_POST
def api_save_attendance(request):
    import json
    user, err = _school_user(request)
    if err:
        return err
    d = json.loads(request.body or b"{}")
    result = svc.save_attendance(user, d.get("student_id"), d.get("date"),
                                 d.get("kind"), d.get("justified", False), d.get("note", ""))
    return JsonResponse({"ok": True, "result": result})


@require_POST
def api_create_fee(request):
    import json
    user, err = _school_user(request)
    if err:
        return err
    d = json.loads(request.body or b"{}")
    f = svc.create_fee(user, d.get("student_id"), d.get("label"), d.get("amount_due"))
    return JsonResponse({"ok": True, "result": {"fee_id": f.id, "balance": str(f.balance)}})


@require_POST
def api_record_payment(request):
    import json
    user, err = _school_user(request)
    if err:
        return err
    d = json.loads(request.body or b"{}")
    result = svc.record_payment(user, d.get("fee_id"), d.get("amount"))
    return JsonResponse({"ok": True, "result": result})
