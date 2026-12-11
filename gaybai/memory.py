"""GAYB Memory: memwa alontèm GAYB AI (V5).

De fonksyon:
- learn(user, content, kind, keywords): anrejistre yon fè ki enpòtan.
  Pa duplike: si menm kontni a egziste deja, n mete l ajou.
- recall(user, query, limit): retwouve memwa ki pi gen rapò ak demann lan
  (korespondans mo kle, pita ki anrejistre pi wo).

GAYB AI pa janm envante memwa: li sèlman li sa ki anrejistre isit la.
"""

from .models import GaybMemory

STOPWORDS = {"the", "a", "an", "de", "la", "le", "les", "un", "une", "et",
             "nan", "ak", "pou", "se", "ki", "yon", "mwen", "ou", "li",
             "nou", "yo", "est", "que", "qui", "je", "tu", "il", "nous",
             "vous", "ils", "and", "of", "to", "in", "is"}


def _keywords(text, max_words=8):
    """Ekstrè mo kle prensipal yo (san mo vid)."""
    words = [w.strip(".,;:!?()\"'").lower() for w in str(text).split()]
    keep = [w for w in words if len(w) > 2 and w not in STOPWORDS]
    return " ".join(dict.fromkeys(keep))[:300]


def learn(user, content, kind="context", keywords=None):
    """Anrejistre yon fè. Si menm kontni a egziste, n mete l ajou (pa duplike)."""
    content = str(content).strip()
    if not content:
        return None
    kws = keywords or _keywords(content)
    mem, created = GaybMemory.objects.update_or_create(
        user=user, content=content,
        defaults={"kind": kind, "keywords": kws},
    )
    return {"id": mem.id, "created": created, "content": mem.content}


def recall(user, query, limit=5):
    """Retounen memwa ki pi gen rapò ak demann lan (lis de chenn)."""
    kws = [w for w in _keywords(query).split() if w]
    qs = GaybMemory.objects.filter(user=user)
    mems = []
    for m in qs[:100]:  # limite scan pou pèfòmans
        score = 0
        for w in kws:
            if w and (w in m.keywords.split() or w in m.content.lower()):
                score += 1
        if score > 0 or not kws:
            mems.append((score, m.updated_at, m.content))
    mems.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [content for _, _, content in mems[:limit]]


def forget(user, content_part):
    """Efase memwa ki genyen yon tèks. Retounen kantite ki efase."""
    count, _ = GaybMemory.objects.filter(user=user, content__icontains=content_part).delete()
    return count


def clear(user):
    """Efase TOUT memwa itilizatè a (sèlman lè li mande l klèman)."""
    count, _ = GaybMemory.objects.filter(user=user).delete()
    return count
