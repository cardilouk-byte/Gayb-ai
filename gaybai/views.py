from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from school import services as svc

from . import agent, tools


def dashboard_data(request):
    """Dashboard entèlijan: statistik + analiz GAYB AI."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Konekte davè."}, status=403)
    stats = svc.school_stats()
    tasks = []
    debts = svc.students_with_debt()
    if debts.exists():
        tasks.append(f"{debts.count()} elèv gen frè lekòl ki pa peye.")
    absents = svc.repeated_absences(3)
    if absents:
        tasks.append(f"{len(absents)} elèv gen absans repete (3+).")
    return JsonResponse({
        "stats": stats,
        "analysis": [
            {"type": "atansyon", "text": f"{len(tasks)} dosye mande atansyon."} if tasks
            else {"type": "ok", "text": "Tout dosye nan lòd."},
            {"type": "rapò", "text": "Analiz pèfòmans akademik disponib nan modil Notes."},
            {"type": "backup", "text": "Sovgad: sèvi ak kòmand 'python manage.py dumpdata' regilyèman."},
        ],
        "tasks": tasks,
        "online": tools.is_online(),
    })


@csrf_exempt
@require_POST
def chat(request):
    """API chat GAYB AI: POST JSON {message: "..."}."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Konekte davè."}, status=403)
    import json
    message = (json.loads(request.body or b"{}").get("message") or "").strip()
    if not message:
        return JsonResponse({"error": "Mesaj vid."}, status=400)
    result = agent.handle_message(request.user, message)
    return JsonResponse(result)


def history(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Konekte davè."}, status=403)
    msgs = agent._history(request.user, limit=50)
    return JsonResponse({"messages": msgs})


def audit(request):
    """Istorik odit - sèl admin+ ka wè li."""
    from .models import AuditLog
    if not request.user.can_manage_users():
        return JsonResponse({"error": "Ou pa gen dwa wè jounal odit la."}, status=403)
    logs = list(agent.user_audit_trail(request.user).values(
        "user__username", "action", "status", "detail", "created_at"))
    return JsonResponse({"logs": logs})
