"""Tès otomatik GAYB AI + modil lekòl la.

Kouri:  python manage.py test
Tès sa yo sèvi ak bazdone tès (pa janm done reyèl elèv yo).
"""

import json
import inspect
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import Client, TestCase

from school.models import AcademicYear, Classroom, SchoolFee, Student, Subject, Teacher
from school.services import finance_summary, school_stats, student_average

User = get_user_model()


class BaseTest(TestCase):
    def setUp(self):
        self.year = AcademicYear.objects.create(name="2026-2027", is_current=True)
        self.admin = User.objects.create_user(
            username="admin", password="test1234!", role="admin", is_staff=True)
        self.secretary = User.objects.create_user(
            username="secretaire", password="test1234!", role="secretaire")
        self.parent = User.objects.create_user(
            username="parent", password="test1234!", role="parent")
        self.cls = Classroom.objects.create(name="6e A", level="Fondamental 6", academic_year=self.year)
        self.math = Subject.objects.create(name="Mathématiques", code="MATH", coefficient=2)
        self.student = Student.objects.create(
            first_name="Marie", last_name="Jean", gender="F", classroom=self.cls,
            academic_year=self.year)
        self.client = Client()


class SchoolServicesTest(BaseTest):
    def test_matricule_auto(self):
        self.assertTrue(self.student.matricule.startswith("SM-2026-"))

    def test_stats(self):
        s = school_stats()
        self.assertEqual(s["students"], 1)
        self.assertEqual(s["girls"], 1)
        self.assertEqual(s["boys"], 0)

    def test_average(self):
        self.student.grades.create(subject=self.math, period="T1", score=80)
        self.student.grades.create(subject=self.math, period="T1", score=90)
        result = student_average(self.student, "T1")
        self.assertEqual(result["average"], 85.0)

    def test_finance(self):
        SchoolFee.objects.create(student=self.student, label="Scolarité T1",
                                 amount_due=5000, amount_paid=2000)
        f = finance_summary()
        self.assertEqual(str(f["outstanding"]), "3000.00")
        self.assertEqual(f["unpaid_records"], 1)


class LoginTest(BaseTest):
    """Tout wòl ki aktif ka konekte sou pòtay la, san is_staff."""

    def test_secretary_can_login(self):
        self.assertTrue(self.client.login(username="secretaire", password="test1234!"))
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)

    def test_parent_can_login(self):
        self.assertTrue(self.client.login(username="parent", password="test1234!"))
        r = self.client.get("/")
        self.assertEqual(r.status_code, 200)

    def test_login_page(self):
        r = self.client.get("/kont/konekte/")
        self.assertEqual(r.status_code, 200)


class PermissionTest(BaseTest):
    def test_parent_cannot_create_student(self):
        from gaybai import tools
        result = tools.execute_tool(self.parent, "create_student",
                                    {"first_name": "X", "last_name": "Y", "gender": "F"})
        self.assertFalse(result["ok"])
        self.assertIn("otorizasyon", result["error"])

    # Konfidansyalite: paran/elèv pa ka chèche done timoun via GAYB AI.
    def test_parent_cannot_search_students(self):
        from gaybai import tools
        result = tools.execute_tool(self.parent, "search_students", {"term": "Jean"})
        self.assertFalse(result["ok"])

    def test_eleve_cannot_get_averages(self):
        from gaybai import tools
        result = tools.execute_tool(self.parent, "student_average",
                                    {"student_id": self.student.id})
        self.assertFalse(result["ok"])

    def test_teacher_can_search_students(self):
        from gaybai import tools
        prof = User.objects.create_user(username="prof5", password="test1234!", role="professeur")
        result = tools.execute_tool(prof, "search_students", {"term": "Jean"})
        self.assertTrue(result["ok"])
        self.assertEqual(result["result"][0]["nom"], "Marie Jean")

    def test_audit_logged_on_refusal(self):
        from gaybai import tools
        from gaybai.models import AuditLog
        tools.execute_tool(self.parent, "create_student", {})
        self.assertTrue(AuditLog.objects.filter(status="refused", action="create_student").exists())

    def test_admin_can_create_teacher(self):
        from gaybai import tools
        result = tools.execute_tool(self.admin, "create_teacher",
                                    {"username": "prof1", "first_name": "Pierre",
                                     "last_name": "Louis"}, confirmed=True)
        self.assertTrue(result["ok"])
        self.assertTrue(User.objects.filter(username="prof1", role="professeur").exists())

    def test_secretary_cannot_create_teacher(self):
        from gaybai import tools
        result = tools.execute_tool(self.secretary, "create_teacher",
                                    {"username": "prof2", "first_name": "A", "last_name": "B"},
                                    confirmed=True)
        self.assertFalse(result["ok"])


class ConfirmationTest(BaseTest):
    """Aksyon ki chanje done mande konfimasyon iman (CONFIRMATION_TOOLS)."""

    def test_tool_waits_for_confirmation(self):
        from gaybai import tools
        result = tools.execute_tool(self.admin, "create_student",
                                    {"first_name": "Ti", "last_name": "Moun", "gender": "F"})
        self.assertTrue(result["needs_confirmation"])
        self.assertFalse(Student.objects.filter(last_name="Moun").exists())

    def test_tool_executes_after_confirmation(self):
        from gaybai import tools
        args = {"first_name": "Ti", "last_name": "Moun", "gender": "F"}
        r1 = tools.execute_tool(self.admin, "create_student", args)
        self.assertTrue(r1["needs_confirmation"])
        r2 = tools.execute_tool(self.admin, "create_student", args, confirmed=True)
        self.assertTrue(r2["ok"])
        self.assertTrue(Student.objects.filter(last_name="Moun").exists())

    def test_agent_confirmation_flow(self):
        payloads = [
            json.dumps({"tool": "create_student",
                        "arguments": {"first_name": "Ana", "last_name": "Pierre", "gender": "F"}}),
            json.dumps({"reply": "Mwen mande konfimasyon."}),
        ]
        seq = iter(payloads)
        with mock.patch("gaybai.agent.llm.chat", side_effect=lambda m: next(seq)):
            self.client.force_login(self.admin)
            r = self.client.post("/gayb/chat/",
                                 {"message": "Kreye yon elèv: Ana Pierre, fi"},
                                 content_type="application/json")
            data = r.json()
            self.assertIn("Konfime", data["reply"])
            self.assertFalse(Student.objects.filter(last_name="Pierre").exists())
        # Itilizatè a konfime → egzekisyon
        r = self.client.post("/gayb/chat/", {"message": "wi"}, content_type="application/json")
        data = r.json()
        self.assertEqual(data["mode"], "confirmed")
        self.assertTrue(Student.objects.filter(last_name="Pierre").exists())

    def test_rejection_cancels_pending(self):
        payloads = [
            json.dumps({"tool": "create_student",
                        "arguments": {"first_name": "Ana", "last_name": "Pierre", "gender": "F"}}),
            json.dumps({"reply": "Mwen mande konfimasyon."}),
            json.dumps({"reply": "Dakò, mwen anile."}),
        ]
        seq = iter(payloads)
        with mock.patch("gaybai.agent.llm.chat", side_effect=lambda m: next(seq)):
            self.client.force_login(self.admin)
            self.client.post("/gayb/chat/", {"message": "Kreye elèv Ana Pierre"},
                             content_type="application/json")
            r = self.client.post("/gayb/chat/", {"message": "non, anile"},
                                 content_type="application/json")
            self.assertEqual(r.json()["mode"], "online")
            self.assertFalse(Student.objects.filter(last_name="Pierre").exists())


class AgentTest(BaseTest):
    """Tès ajan GAYB AI ak yon modèl moke (pa gen bezwen kle API pou teste)."""

    def _mock_llm(self, payloads):
        seq = iter(payloads)
        return mock.patch("gaybai.agent.llm.chat", side_effect=lambda m: next(seq))

    def test_stats_question(self):
        payloads = [
            json.dumps({"tool": "get_school_stats", "arguments": {}}),
            json.dumps({"reply": "Lekòl la gen 1 elèv enskri."}),
        ]
        with self._mock_llm(payloads):
            self.client.force_login(self.admin)
            r = self.client.post("/gayb/chat/", {"message": "Konbyen elèv lekòl la genyen?"},
                                 content_type="application/json")
        data = r.json()
        self.assertEqual(data["mode"], "online")
        self.assertIn("1 elèv", data["reply"])
        self.assertEqual(data["tool_results"][0]["result"]["students"], 1)

    def test_local_fallback_without_llm(self):
        with mock.patch("gaybai.agent.llm.chat", side_effect=ConnectionError("no network")):
            self.client.force_login(self.admin)
            r = self.client.post("/gayb/chat/",
                                 {"message": "Konbyen elèv genyen?"}, content_type="application/json")
        data = r.json()
        self.assertEqual(data["mode"], "local")
        self.assertIn("Mòd lokal", data["reply"])

    def test_chat_requires_login(self):
        r = self.client.post("/gayb/chat/", {"message": "hi"}, content_type="application/json")
        self.assertEqual(r.status_code, 403)


class ValidationTest(BaseTest):
    """Tès pou koreksyon validasyon (update_student, assign_teacher)."""

    def test_update_student_bad_classroom(self):
        from school.services import update_student
        with self.assertRaises(LookupError):
            update_student(self.admin, self.student.id, {"classroom_id": 9999})

    def test_update_student_bad_type(self):
        from school.services import update_student
        with self.assertRaises(ValueError):
            update_student(self.admin, self.student.id, {"classroom_id": "abc"})

    def test_assign_unknown_teacher(self):
        from school.services import assign_teacher_to_class
        with self.assertRaises(LookupError):
            assign_teacher_to_class(self.admin, 9999, self.cls.id)

    def test_assign_real_teacher(self):
        from school.services import assign_teacher_to_class
        t = Teacher.objects.create(user=User.objects.create_user(
            username="prof9", password="test1234!", role="professeur"))
        c = assign_teacher_to_class(self.admin, t.id, self.cls.id)
        self.assertEqual(c.main_teacher_id, t.id)


class GestionApiTest(BaseTest):
    """Tès ekran jesyon: nòt, absans, peman."""

    def test_gestion_page(self):
        self.client.force_login(self.admin)
        r = self.client.get("/jesyon/")
        self.assertEqual(r.status_code, 200)

    def test_grade_screen(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/grades/save/", {
            "student_id": self.student.id, "subject_id": self.math.id,
            "period": "T1", "score": 85}, content_type="application/json")
        self.assertEqual(r.json()["ok"], True)
        self.assertTrue(self.student.grades.filter(score=85).exists())

    def test_grade_invalid_score(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/grades/save/", {
            "student_id": self.student.id, "subject_id": self.math.id,
            "period": "T1", "score": 150}, content_type="application/json")
        self.assertEqual(r.status_code, 500)

    def test_attendance_screen(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/attendance/save/", {
            "student_id": self.student.id, "date": "2026-12-10",
            "kind": "absence", "justified": False}, content_type="application/json")
        self.assertEqual(r.json()["ok"], True)
        self.assertTrue(self.student.attendance.filter(kind="absence").exists())

    def test_fee_and_payment(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/fees/create/", {
            "student_id": self.student.id, "label": "Scolarité T1",
            "amount_due": 5000}, content_type="application/json")
        fee_id = r.json()["result"]["fee_id"]
        r = self.client.post("/api/fees/pay/", {
            "fee_id": fee_id, "amount": 2000}, content_type="application/json")
        data = r.json()
        self.assertEqual(data["ok"], True)
        self.assertEqual(data["result"]["balance"], "3000.00")
        # Peman ki depase balans lan dwe refize
        r = self.client.post("/api/fees/pay/", {
            "fee_id": fee_id, "amount": 9999}, content_type="application/json")
        self.assertEqual(r.status_code, 500)

    def test_parent_blocked_from_gestion_api(self):
        self.client.force_login(self.parent)
        r = self.client.post("/api/grades/save/", {}, content_type="application/json")
        self.assertEqual(r.status_code, 403)


class SecurityFixTest(BaseTest):
    """Korèksyon sekirite Pakèt 5: bug odit konfimasyon + pwoteksyon API elèv."""

    def test_confirmed_action_writes_audit(self):
        """Konfimasyon an pa dwe tonbe: audit la dwe enpòte nan agent.py."""
        from gaybai import agent, tools
        self.assertTrue(hasattr(agent, "audit"))
        from gaybai.models import AuditLog
        args = {"first_name": "Ti", "last_name": "Moun", "gender": "F"}
        r1 = tools.execute_tool(self.admin, "create_student", args)
        self.assertTrue(r1["needs_confirmation"])
        r2 = tools.execute_tool(self.admin, "create_student", args, confirmed=True)
        self.assertTrue(r2["ok"])
        self.assertTrue(AuditLog.objects.filter(action="create_student", status="ok").exists())

    def test_parent_blocked_from_students_api(self):
        """API /api/students/ se done timoun: paran pa gen dwa wè l."""
        self.client.force_login(self.parent)
        r = self.client.get("/api/students/")
        self.assertEqual(r.status_code, 403)

    def test_teacher_can_use_students_api(self):
        prof = User.objects.create_user(username="profapi", password="test1234!", role="professeur")
        self.client.force_login(prof)
        r = self.client.get("/api/students/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["students"][0]["matricule"], self.student.matricule)

    def test_csrf_not_exempt(self):
        """Pa gen csrf_exempt kounye a: tout POST API pwoteje."""
        from gaybai import views as gviews
        from school import views as sviews
        for v in (gviews.chat, sviews.api_save_grade, sviews.api_save_attendance,
                  sviews.api_create_fee, sviews.api_record_payment):
            src = inspect.getsource(v)
            self.assertNotIn("csrf_exempt", src)


class RobustnessTest(BaseTest):
    """Pakèt 6: otantifikasyon sou POST API + jesyon JSON pa valab."""

    def test_anonymous_post_grade_not_500(self):
        r = self.client.post("/api/grades/save/", {}, content_type="application/json")
        self.assertIn(r.status_code, (302, 403))  # login redirect oswa 403, PA 500

    def test_anonymous_post_all_apis_not_500(self):
        for u in ("/api/attendance/save/", "/api/fees/create/", "/api/fees/pay/"):
            r = self.client.post(u, {}, content_type="application/json")
            self.assertIn(r.status_code, (302, 403), u)

    def test_invalid_json_grade(self):
        self.client.force_login(self.admin)
        r = self.client.post("/api/grades/save/", b"{no es json", content_type="application/json")
        self.assertEqual(r.status_code, 400)
        self.assertIn("JSON", r.json()["error"])

    def test_invalid_json_chat(self):
        self.client.force_login(self.admin)
        r = self.client.post("/gayb/chat/", b"{{{", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_login_required_on_post_apis(self):
        """Chak POST API gen @login_required (verifye pa tèks sous la)."""
        from school import views as sviews
        for v in (sviews.api_save_grade, sviews.api_save_attendance,
                  sviews.api_create_fee, sviews.api_record_payment):
            self.assertIn("login_required", inspect.getsource(v))
