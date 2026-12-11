# SmartSchool - École Sainte-Marie + GAYB AI

Aplikasyon jesyon lekòl pou Ayiti ak yon asistan IA reyèl (GAYB AI)
ki gen aksè kontwole sou done lekòl la.

## Sekirite (pwen ki enpòtan)

- **Koneksyon**: tout wòl (Sekretè, Direktè, Pwofesè, Paran...) konekte sou
  `/kont/konekte/`, pa sou login admin an. `is_staff` sèlman pou `/admin/`.
- **Konfidansyalite done timoun**: zouti `search_students`, `student_average`,
  `class_performance`, `repeated_absences` mande wòl **professeur+**.
  Paran ak elèv pa ka chèche done lòt timoun via GAYB AI.
- **API elèv pwoteje**: `/api/students/` refize paran/elèv (menm règ zouti yo).
- **Otantifikasyon sou tout POST API**: `api_save_grade`, `api_save_attendance`,
  `api_create_fee`, `api_record_payment` gen `@login_required`. Yon demann
  san koneksyon resevwa redireksyon/403, pa janm erè 500.
- **JSON valide**: kò JSON ki pa valab ap bay yon erè 400 kontwole
  ("JSON pa valab"), pa janm eksepsyon 500.
- **Konfimasyon iman**: tout zouti ki chanje done (kreye elèv/pwofesè/klas,
  modifye fich, afekte pwofesè) pa egzekite jiskaske itilizatè a reponn "wi".
  Chak konfimasyon anrejistre nan jounal odit la.
- **CSRF pwoteje**: pa gen `csrf_exempt` nan okenn API. Tout POST (chat,
  nòt, absans, peman) mande token CSRF Django (`X-CSRFToken`).
- **Pwodiksyon**: aplikasyon an refize demare ak `DEBUG=False` san yon
  `SECRET_KEY` vrè nan `.env`.
- Aksyon sensitif (efase, kloti ane, restorè backup) pa ekspoze kòm zouti:
  yo rete manyèl nan /admin/.

## Enstalisyon (Windows)

```bat
cd Gayb-ai
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env    # epi ouvri .env pou mete SECRET_KEY ak MISTRAL_API_KEY
python manage.py migrate
python manage.py createsuperuser
python manage.py test     # 40 tès dwe pase
python manage.py runserver
```

Louvri http://127.0.0.1:8000/kont/konekte/ pou konekte. Apre w ap wè
Dashboard entèlijan + Chat GAYB AI, epi lyen "Jesyon lekòl la"
(nòt, absans, peman).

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
Admin ekri/pale  →  index.html (Web Speech API pou vwa, repons an vwa)
                 →  POST /gayb/chat/
                 →  gaybai/agent.py (sèvo + bouk planifikasyon + konfimasyon)
                 →  gaybai/llm.py   (Mistral API → Ollama → mòd lokal)
                 →  gaybai/tools.py (12 zouti kontwole + pèmisyon)
                 →  school/services.py (validasyon + done reyèl)
                 →  AuditLog (tout aksyon anrejistre)
```

Pwen sekirite:
- Modèl IA pa janm ekri SQL ni kòd lib. Li sèlman chwazi yon zouti
  nan `gaybai/tools.py` ak paramèt JSON valide.
- Chak zouti gen yon `min_role`. `execute_tool` verifye wòl itilizatè a
  anvan egzekisyon; refi yo anrejistre nan jounal odit.
- Zouti `CONFIRMATION_TOOLS` mande konfimasyon iman (PendingAction).

## Zouti GAYB AI genyen kounye a

| Zouti | Wòl minimòm | Sa li fè |
|---|---|---|
| get_school_stats | nenpòt | Kantite elèv/fi/gason/pwofesè/klas (pa gen done pèsonèl) |
| search_students | professeur | Chèche elèv pa non/matricule |
| student_average | professeur | Mwayèn yon elèv |
| class_performance | professeur | Pèfòmans yon klas |
| repeated_absences | professeur | Elèv ki gen absans repete |
| create_student | secretaire | Enskri elèv (matricule otomatik) + konfimasyon |
| update_student | secretaire | Modifye fich elèv + konfimasyon |
| finance_summary | directeur | Bilan finansye |
| students_with_debt | directeur | Elèv ki dwe frè |
| create_teacher | admin | Kreye kont pwofesè + konfimasyon |
| create_classroom | admin | Kreye klas + konfimasyon |
| assign_teacher_to_class | admin | Plase pwofesè nan klas + konfimasyon |

## Tès

```bash
python manage.py test
```

Tès yo kouvri: koneksyon pou tout wòl, konfidansyalite (paran bloke sou
chat AK API), konfimasyon iman (tann + konfime + anile + odit konfimasyon),
matricule otomatik, statistik, mwayèn, finans, pèmisyon, odit, ajan ak
modèl moke, mòd lokal, validasyon, pwoteksyon CSRF, otantifikasyon sou
POST API, jesyon JSON pa valab.

## Pwochain etap (pa implemente ankò - pa manti)

- **Pòtay paran/elèv**: pa gen ekran pou paran/elèv wè nòt pitit yo ankò.
- **PostgreSQL**: bazdone a se SQLite; li pa adapte pou plizyè itilizatè
  an menm tan nan yon lekòl reyèl.
- **Sovgad otomatik**: fèt manyèl ak `dumpdata`/`loaddata` kounye a.
- Emplois du temps (AI Scheduler), analiz fichye (PDF/Word/Excel), vizyon,
  rechèch entènèt, automatisation: pa gen modil ankò.


---

## GAYB AI V5 — Sa ki nouvo

### GAYB Brain (ajan entèlijan)
- Verifikasyon reyèl nan bazdone a apre chak aksyon ki konfime (pa janm di "siksè" san verifye).
- Modèl la ka POZE KESYON lè demann lan pa klè.
- Validasyon estrikti JSON ak reeseye otomatik (5 etap maks).

### GAYB Tools (22 zouti)
- Nouvo: matyè (create_subject, list_subjects), nòt (save_grade), absans (save_attendance),
  biletèn (student_bulletin), elèv nan difikilte (struggling_students), frè (create_fee),
  peman (record_payment), lis pwofesè/klas, memwa (remember_fact, recall_facts).
- Chak zouti: schema paramèt, pèmisyon minim, odit, jesyon erè, tès.

### GAYB Memory (memwa alontèm)
- `remember_fact` / "sonje sa": GAYB sonje enfòmasyon ou bay l.
- Memwa ki gen rapò ak demann lan antre otomatikman nan kontèks konvèsasyon an.
- `forget` / `clear` pou efase. Chak itilizatè gen memwa pa l (izole).

### Sekirite ak kòd HTTP
- Operasyon finansye/akademik anba transaction.atomic (+ select_for_update sou peman).
- Erè API: 400 (done invalide), 403 (pèmisyon), 404 (pa jwenn) — pa gen 500 sou demann move.

### Kòman pote migrasyon V5 sou pye
```
python manage.py migrate    # migrasyon 0002_gaybmemory
python manage.py test       # tout tès yo
```

### Sa ki rete (pa fèt ankò)
- Vwa Kreyòl natif natal (Web Speech API sèlman kounye a).
- Analiz PDF/Word/Excel (GAYB Vision).
- Rechèch entènèt (GAYB Web).
- PostgreSQL (toujou SQLite; DATABASES la pare pou chanje).
