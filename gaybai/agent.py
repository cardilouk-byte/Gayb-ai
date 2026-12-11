"""Ajan GAYB AI: sèvo, planifikasyon, tool calling ak konfimasyon iman.

Sik la:
1. Si itilizatè a gen yon aksyon ki tann konfimasyon (PendingAction) epi
   li reponn "wi / konfime / ok", n egzekite aksyon an kounye a.
2. Sinon n voye demann an bay modèl IA a ak lis zouti yo.
3. Si modèl la mande yon zouti ki chanje done, tools.execute_tool pa
   egzekite l jiskaske gen konfimasyon; n anrejistre yon PendingAction
   epi GAYB AI mande itilizatè a konfime.
4. Tout bagay anrejistre nan Conversation + AuditLog.

Si modèl IA pa disponib (pa gen entènèt, pa gen kle), GAYB AI mòd lokal
reponn ak rechèch dirèk nan bazdone a pou kesyon senp yo.
"""

import json

from django.conf import settings

from . import llm, tools
from .models import AuditLog, Conversation, PendingAction

SYSTEM_PROMPT = """Ou se GAYB AI, asistan entèlijant aplikasyon SmartSchool
(École Sainte-Marie, Ayiti). Ou pale kreyòl ayisyen ak franse.

Règ ou:
- Ou sèlman itilize zouti (tools) ki bay la pou aksè done. Pa janm envante chif.
- Pou aksyon ki chanje done (kreye, modifye), anons sa w pral fè. Sistèm nan
  ap mande itilizatè a konfime anvan egzekisyon. Pa eseye kontounen sa.
- Si yon zouti refize aksyon la pou rezon pèmisyon, di itilizatè a vrè,
  e pa eseye kontounen règ la.
- Si ou pa gen zouti pou yon demann, di l sanserèman.
- Repons ou dwe kout, klè, ak chif ki soti nan rezilta zouti yo.
"""

CONFIRM_WORDS = ("wi", "oui", "yes", "ok", "konfime", "confirmé", "confirme", "confirmer",
                 "aprouve", "approuve", "fè l", "fe l", "go")


def _history(user, limit=20):
    msgs = Conversation.objects.filter(user=user).order_by("-id")[:limit]
    return [{"role": m.role, "content": m.content} for m in reversed(msgs)]


def _save(user, role, content):
    Conversation.objects.create(user=user, role=role, content=content)


def _local_fallback(question):
    """Mòd lokal: reponn kesyon estatistik san modèl IA distan."""
    stats = tools.TOOLS[0]["run"](None, {})
    q = question.lower()
    if any(w in q for w in ("konbyen", "elèv", "eleve", "élève", "students")):
        return (f"Mòd lokal (pa gen koneksyon modèl IA). Statistik lekòl la: "
                f"{stats['students']} elèv enskri ({stats['girls']} fi, {stats['boys']} gason), "
                f"{stats['teachers']} pwofesè, {stats['classes']} klas. "
                "Pou konvèsasyon konplè, konekte entènèt oswa demare Ollama.")
    return ("Mòd lokal: mwen pa ka trete demann konplèks sa a san modèl IA "
            "(verifye kle Mistral nan .env oswa si Ollama ap kouri). "
            "Men statistik lekòl la: " + json.dumps(stats))


def _try_confirm_pending(user, message):
    """Si itilizatè a konfime yon aksyon ki tann, egzekite l. Retounen dict oswa None."""
    pending = PendingAction.objects.filter(user=user).first()
    if not pending:
        return None
    if message.strip().lower() in CONFIRM_WORDS:
        PendingAction.objects.filter(id=pending.id).delete()
        result = tools.execute_tool(user, pending.tool, json.loads(pending.arguments),
                                    confirmed=True)
        audit.log(user, f"confirm_{pending.tool}", pending.arguments[:500],
                  status="confirmed" if result.get("ok") else "failed",
                  detail=str(result)[:300])
        reply = ("✅ Konfime. Mwen egzekite: " + pending.tool + ". Rezilta: "
                 + json.dumps(result.get("result", result.get("error")), default=str, ensure_ascii=False))
        return {"reply": reply,
                "tool_results": [{"tool": pending.tool, "arguments": json.loads(pending.arguments),
                                  "result": result}],
                "mode": "confirmed"}
    # Lòt demann: n anile aksyon ki tann nan pou sekirite.
    PendingAction.objects.filter(id=pending.id).delete()
    return None


def handle_message(user, message):
    """Pwen antre prensipal. Retounen dict {reply, tool_results, mode}."""
    if not getattr(user, "is_authenticated", False):
        raise PermissionError("Ou dwe konekte pou sèvi ak GAYB AI.")

    _save(user, "user", message)

    confirmed = _try_confirm_pending(user, message)
    if confirmed:
        _save(user, "assistant", confirmed["reply"])
        return confirmed

    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + _history(user)

    try:
        reply, tool_results = _run_llm_with_tools(user, messages)
        mode = "online"
    except ConnectionError:
        reply, tool_results = _local_fallback(message), []
        mode = "local"

    _save(user, "assistant", reply)
    return {"reply": reply, "tool_results": tool_results, "mode": mode}


def _run_llm_with_tools(user, messages):
    tool_results = []
    tool_menu = "\n".join(f"- {t['name']}: {t['description']} (params: {json.dumps(t['parameters'])})"
                          for t in tools.TOOLS)
    for _ in range(5):
        prompt = (
            SYSTEM_PROMPT
            + "\nZOUTI DISPO:\n" + tool_menu
            + "\nSi ou bezwen done oswa fè yon aksyon, reponn SÈLMAN ak JSON:\n"
              '{"tool": "<non zouti>", "arguments": {...}}\n'
              "Si ou gen tout enfòmasyon pou reponn itilizatè a, reponn SÈLMAN ak JSON:\n"
              '{"reply": "<tèks repons ou>"}\n'
        )
        raw = llm.chat([{"role": "system", "content": prompt}] + messages)
        payload = _extract_json(raw)
        if payload is None:
            return raw, tool_results
        if "reply" in payload:
            return payload["reply"], tool_results
        name, args = payload.get("tool"), payload.get("arguments", {})
        result = tools.execute_tool(user, name, args)
        tool_results.append({"tool": name, "arguments": args, "result": result})
        if result.get("needs_confirmation"):
            PendingAction.objects.create(user=user, tool=name, arguments=json.dumps(args))
            return ("⚠ Sa pral chanje done nan sistèm nan. Konfime ou vle m fè sa? "
                    "(Reponn 'wi' pou konfime, oswa ekri lòt bagay pou anile.)"), tool_results
        messages = messages + [
            {"role": "assistant", "content": raw},
            {"role": "user", "content": f"Rezilta zouti {name}: {json.dumps(result, default=str)}. "
                                        "Kontinye (reponn ou rele yon lòt zouti)."},
        ]
    return ("Mwen sispann apre 5 etap pou evite bouk. Men rezilta yo: "
            + json.dumps(tool_results, default=str)), tool_results


def _extract_json(text):
    """Ekstrè premye objè JSON ki nan repons modèl la."""
    text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    start = text.find("{")
    while start != -1:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(text[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = text.find("{", start + 1)
    return None


def user_audit_trail(user):
    """Dènye aksyon GAYB AI pou dashboard Admin an."""
    return AuditLog.objects.filter(user=user)[:30]
