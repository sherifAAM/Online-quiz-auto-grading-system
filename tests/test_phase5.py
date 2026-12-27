import os, re, sys, unittest
from datetime import timedelta
from unittest.mock import patch
os.environ["SCHEDULER_ENABLED"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from app import create_app
from models import db, now, User, Attempt, Question, Quiz, Result, AuditLog, AnswerOption, Answer, AnswerSelection
from database.seed import seed
from services import timer, attempts
from services.grading import MultipleSelectStrategy, ShortAnswerStrategy
from werkzeug.security import generate_password_hash

S1, INS, ADM, PW = "s1@zewailcity.edu.eg", "ins@zewailcity.edu.eg", "admin@zewailcity.edu.eg", {"s1": "Study1234", "ins": "Teach1234", "adm": "Admin1234"}

class Base(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://", "TESTING": True})
        with self.app.app_context(): db.create_all(); seed()
        self.c, self.i, self.a = self.app.test_client(), self.app.test_client(), self.app.test_client()
    def login(self, client, email, pw): return client.post("/login", data={"email": email, "password": pw})
    def student(self): self.login(self.c, S1, PW["s1"])
    def instructor(self): self.login(self.i, INS, PW["ins"])
    def admin(self): self.login(self.a, ADM, PW["adm"])
    def correct_form(self):
        with self.app.app_context():
            return {f"q{q.question_id}": (q.options[0].text if q.type == "ShortAnswer" else [str(o.option_id) for o in q.options if o.is_correct])
                    for q in Question.query.all()}
    def take(self, form=None):  # student starts quiz 1 and submits attempt 1
        self.c.post("/student/quiz/1/start"); self.c.post("/student/attempt/1", data=form or self.correct_form())

class Tests(Base):
    def test_multiple_select_is_all_or_nothing_and_short_answer_ignores_case(self):  # FR-17
        with self.app.app_context():
            q = db.session.get(Question, 2); right = [o for o in q.options if o.is_correct]
            part = Answer(selections=[AnswerSelection(option_id=right[0].option_id)])
            full = Answer(selections=[AnswerSelection(option_id=o.option_id) for o in right])
            self.assertFalse(MultipleSelectStrategy().correct(q, part)); self.assertTrue(MultipleSelectStrategy().correct(q, full))
            self.assertTrue(ShortAnswerStrategy().correct(db.session.get(Question, 4), Answer(response_text="  Software Requirements SPECIFICATION ")))
    def test_deadline_is_earlier_of_limit_and_closing_time(self):  # FR-13/14
        t = now(); self.assertEqual(timer.deadline(t, 30, t + timedelta(minutes=10)), t + timedelta(minutes=10))
        self.assertEqual(timer.deadline(t, 30, t + timedelta(hours=2)), t + timedelta(minutes=30))
    def test_autosave_then_auto_submit_grades_last_saved_answers(self):  # FR-14, FR-15, FR-16
        self.student(); self.c.post("/student/quiz/1/start")
        self.assertEqual(self.c.post("/student/attempt/1/save", data=self.correct_form()).status_code, 200)
        with self.app.app_context(): db.session.get(Attempt, 1).expires_at = now() - timedelta(minutes=1); db.session.commit()
        self.assertEqual(self.c.post("/student/attempt/1/save", data=self.correct_form()).status_code, 409)  # time is over
        with self.app.app_context():
            attempts.sweep_expired(); a = db.session.get(Attempt, 1)
            self.assertEqual((a.status, a.submission_type, a.result.percentage), ("Graded", "Automatic", 100))
    def test_manual_release_policy_hides_score_until_released(self):  # FR-11
        with self.app.app_context(): db.session.get(Quiz, 1).release_policy = "Manual"; db.session.commit()
        self.student(); self.take(); self.instructor()
        self.assertIn(b"Results are pending", self.c.get("/student/attempt/1/result").data)
        self.i.post("/instructor/quizzes/1/release")
        self.assertIn(b"PASSED", self.c.get("/student/attempt/1/result").data)
    def test_immediate_policy_withholds_answers_until_attempts_are_used(self):  # FR-11, FR-18
        self.student(); self.take()
        page = self.c.get("/student/attempt/1/result").data
        self.assertIn(b"PASSED", page); self.assertNotIn(b"Correct answer:", page)
        with self.app.app_context(): db.session.get(Quiz, 1).max_attempts = 1; db.session.commit()
        self.assertIn(b"Correct answer:", self.c.get("/student/attempt/1/result").data)
    def test_key_correction_regrades_attempts_after_confirmation(self):  # FR-21
        self.student(); self.take(); self.instructor()
        with self.app.app_context(): new = [o for o in db.session.get(Question, 1).options if not o.is_correct][0].option_id
        data = {"correct": str(new), "points": "2"}
        self.assertIn(b"<b>1</b>", self.i.post("/instructor/quizzes/1/questions/1/key", data=data).data)  # preview shows the count
        self.i.post("/instructor/quizzes/1/questions/1/key", data={**data, "confirm": "1"})
        with self.app.app_context():
            r = Result.query.first()
            self.assertEqual((r.percentage, r.grading_status), (75.0, "Regraded"))
            self.assertEqual(AuditLog.query.filter_by(action="KEY_CORRECTED").count(), 1)
    def test_regrade_failure_changes_nothing(self):  # FR-21 all-or-nothing
        self.student(); self.take(); self.instructor()
        with self.app.app_context(): new = [o for o in db.session.get(Question, 1).options if not o.is_correct][0].option_id
        with patch("services.grading.regrade", side_effect=RuntimeError("boom")):
            self.i.post("/instructor/quizzes/1/questions/1/key", data={"correct": str(new), "points": "2", "confirm": "1"})
        with self.app.app_context():
            self.assertEqual(Result.query.first().percentage, 100)
            self.assertEqual([o.text for o in db.session.get(Question, 1).options if o.is_correct], ["MVC"])
    def test_removed_student_cannot_start_but_keeps_history(self):  # FR-05
        self.student(); self.take(); self.instructor()
        self.i.post("/instructor/courses/1/roster/1/remove")
        self.assertEqual(self.c.post("/student/quiz/1/start").status_code, 403)
        with self.app.app_context(): self.assertEqual(Attempt.query.count(), 1)
    def test_admin_rules_and_forced_password_change(self):  # FR-04
        self.admin()
        r = self.a.post("/admin/users", data={"full_name": "New Inst", "email": "new@zewailcity.edu.eg", "role": "Instructor"}, follow_redirects=True)
        temp = re.search(r"password for new@zewailcity.edu.eg: (\S+) \(", r.get_data(as_text=True)).group(1)
        self.assertIn(b"already registered", self.a.post("/admin/users", data={"full_name": "X", "email": "new@zewailcity.edu.eg", "role": "Instructor"}, follow_redirects=True).data)
        r = self.a.post("/admin/users/1/edit", data={"full_name": "Admin User", "email": ADM, "role": "Administrator", "status": "Deactivated"}, follow_redirects=True)
        self.assertIn(b"cannot demote or deactivate your own account", r.data)
        n = self.app.test_client(); resp = self.login(n, "new@zewailcity.edu.eg", temp)
        self.assertIn("/change-password", resp.headers["Location"]); self.assertIn("/change-password", n.get("/instructor/").headers["Location"])
        n.post("/change-password", data={"password": "Newpass123", "confirm": "Newpass123"})
        self.assertEqual(n.get("/instructor/").status_code, 200)
    def test_audit_log_filter_and_activity_report(self):  # FR-22
        self.student(); self.admin()
        page = self.a.get("/admin/audit?action=LOGIN&report=1").data
        self.assertIn(b"LOGIN", page); self.assertIn(b"Logins: 2", page); self.assertNotIn(b"ACCESS_DENIED", page)
    def test_csv_export_and_other_instructor_is_denied(self):  # FR-19, FR-03
        self.instructor(); csv = self.i.get("/instructor/quizzes/1/grades.csv")
        self.assertIn(b"Course,Quiz,Student ID", csv.data); self.assertIn(b"Ali Hassan", csv.data)
        with self.app.app_context():
            db.session.add(User(full_name="Other", email="o@zewailcity.edu.eg", role="Instructor", password_hash=generate_password_hash("Other1234"))); db.session.commit()
        o = self.app.test_client(); self.login(o, "o@zewailcity.edu.eg", "Other1234")
        self.assertEqual(o.get("/instructor/quizzes/1/grades.csv").status_code, 403)
        with self.app.app_context(): self.assertEqual(AuditLog.query.filter_by(action="ACCESS_DENIED").count(), 1)
    def test_distribution_counts_best_percentages(self):  # FR-20
        self.instructor(); self.assertIn(b"No graded attempts", self.i.get("/instructor/quizzes/1/distribution").data)
        self.student(); self.take()
        page = self.i.get("/instructor/quizzes/1/distribution").data
        self.assertIn(b"Class average", page); self.assertIn(b"100.0", page)
    def test_question_search_and_published_question_is_locked(self):  # FR-06, FR-07
        self.instructor()
        self.assertIn(b"stand for", self.i.get("/instructor/questions?q=SRS").data)
        self.assertIn(b"No questions match", self.i.get("/instructor/questions?q=zzzz").data)
        r = self.i.post("/instructor/questions/1/edit", data={"type": "SingleChoice", "text": "Changed", "points": "1", "options": "a\nb", "correct": "1"}, follow_redirects=True)
        self.assertIn(b"locked", r.data)
        with self.app.app_context(): self.assertNotEqual(db.session.get(Question, 1).text, "Changed")
    def test_unpublish_only_without_attempts(self):  # FR-10
        self.instructor(); self.student(); self.take()
        self.i.post("/instructor/quizzes/1/unpublish")
        with self.app.app_context(): self.assertEqual(db.session.get(Quiz, 1).status, "Published")
        self.assertEqual(self.i.post("/instructor/quizzes/1/extend", data={"closes_at": "2020-01-01T10:00"}, follow_redirects=True).status_code, 200)
class Pages(Base):
    def test_every_page_renders(self):  # catches template errors on screens the other tests do not open
        self.student(); self.instructor(); self.admin()
        self.c.post("/student/quiz/1/start")
        for client, urls in ((self.c, ["/student/", "/student/results", "/student/attempt/1", "/change-password"]),
                             (self.i, ["/instructor/", "/instructor/questions", "/instructor/questions/1/edit", "/instructor/courses/1/roster", "/instructor/quizzes/1",
                                       "/instructor/quizzes/1/preview", "/instructor/quizzes/1/grades", "/instructor/quizzes/1/grades/3", "/instructor/quizzes/1/distribution",
                                       "/instructor/quizzes/1/questions/1/key"]),
                             (self.a, ["/admin/users", "/admin/audit"]), (self.app.test_client(), ["/login", "/register"])):
            for u in urls: self.assertEqual(client.get(u).status_code, 200, u)
if __name__ == "__main__": unittest.main()
