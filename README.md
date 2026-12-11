# SmartSchool - École Sainte-Marie + GAYB AI

Aplikasyon jesyon lekòl pou Ayiti ak yon asistan IA reyèl (GAYB AI)
ki gen aksè kontwole sou done lekòl la.

## Enstalisyon (Windows)

```bat
cd smartschool
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env    # epi ouvri .env pou mete SECRET_KEY ak MISTRAL_API_KEY
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Louvri http://127.0.0.1:8000 - ou pral mande konekte, apre w ap wè
Dashboard entèlijan + Chat GAYB AI.

## Konfigirasyon API

1. Kreye yon kont sou https://console.mistral.ai
2. Kreye yon kle API nan "API Keys"
3. Mete l nan `.env`: `MISTRAL_API_KEY=sk-...`
4. Verifye: `AI_PROVIDER=mistral`

### Mod lokal (Ollama) - san entènèt

```bat
winget install Ollama.Ollama
ollama pull mistral
```

Nan `.env`: `AI_PROVIDER=ollama`

Kite `AI_PROVIDER=mistral`: si entènèt oswa kle pa mache, GAYB AI otomatikman
eseye Ollama, epi si li pa la tou, li pase an **mòd lokal**: statistik,
rechèch elèv ak lòt fonksyon bazdone kontinye mache (san konvèsasyon avanse).

## Ki jan GAYB AI mache (achitekti)

```
Admin ekri/pale  →  index.html (Web Speech API pou vwa)
                 →  POST /gayb/chat/
                 →  gaybai/agent.py (sèvo + bouk planifikasyon)
                 →  gaybai/llm.py   (Mistral API → Ollama → mòd lokal)
                 →  gaybai/tools.py (12 zouti kontwole)
                 →  school/services.py (verifye pèmisyon + aji sou done reyèl)
                 →  AuditLog (tout aksyon anrejistre)
```

Pwen sekirite:
- Modèl IA pa janm ekri SQL ni kòd lib. Li sèlman chwazi yon zouti
  nan `gaybai/tools.py` ak paramèt JSON valide.
- Chak zouti gen yon `min_role`. `execute_tool` verifye wòl itilizatè a
  anvan egzekisyon; refi yo anrejistre nan jounal odit.
- Aksyon sensitif (efase, kloti ane, restorè backup) pa ekspoze kòm zouti:
  yo rete manyèl nan /admin/.

## Zouti GAYB AI genyen kounye a

| Zouti | Wòl minimòm | Sa li fè |
|---|---|---|
| get_school_stats | nenpòt | Kantite elèv/fi/gason/pwofesè/klas |
| search_students | nenpòt | Chèche elèv pa non/matricule |
| student_average | nenpòt | Mwayèn yon elèv |
| class_performance | nenpòt | Pèfòmans yon klas |
| repeated_absences | nenpòt | Elèv ki gen absans repete |
| create_student | secretaire | Enskri elèv (matricule otomatik) |
| update_student | secretaire | Modifye fich elèv |
| finance_summary | directeur | Bilan finansye |
| students_with_debt | directeur | Elèv ki dwe frè |
| create_teacher | admin | Kreye kont pwofesè |
| create_classroom | admin | Kreye klas |
| assign_teacher_to_class | admin | Plase pwofesè nan klas |

## Tès

```bash
python manage.py test
```

Tès yo kouvri: matricule otomatik, statistik, mwayèn, finans,
pèmisyon (parent refize, admin otorize), odit, ajan ak modèl moke,
mòd lokal san entènèt, e chat san koneksyon (403).

## Pwochain etap (pa implemente ankò - pa manti)

- Emplois du temps (AI Scheduler): pa gen modèl orè nan bazdone a.
- Sauvegarde/Restauration pa GAYB AI: fèt manyèl ak `dumpdata`/`loaddata`
  pou sekirite done timoun yo.
- Site vitrine: pa gen modil ankò; sèlman Super Admin ka konfigire l lè l ap egziste.
- Voix: rekonèt vwa ak Web Speech API (Chrome/Edge); li reponn an vwa
  se pwochen etap la.
