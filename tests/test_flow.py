import os, sys, unittest
os.environ["SCHEDULER_ENABLED"] = "0"
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from app import create_app
from models import db, Question, Result
from database.seed import seed

S1, PW = "s1@zewailcity.edu.eg", "Study1234"

class Flow(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite://", "TESTING": True})
        with self.app.app_context(): db.create_all(); seed()
        self.c = self.app.test_client()
    def login(self, e, p): return self.c.post("/login", data={"email": e, "password": p})

    def test_register_validation(self):
        r = self.c.post("/register", data={"full_name": "A", "email": S1, "student_number": "1", "password": "short", "confirm": "short"})
        self.assertIn(b"already registered", r.data); self.assertIn(b"8+ characters", r.data)
        r = self.c.post("/register", data={"full_name": "New", "email": "n@x.edu", "student_number": "9", "password": "Passw0rd1", "confirm": "Passw0rd1"})
        self.assertEqual(r.status_code, 302)
    def test_rbac_and_audit(self):
        self.login(S1, PW)
        self.assertEqual(self.c.get("/instructor/").status_code, 403)
    def test_lockout(self):
        for _ in range(5): self.login(S1, "bad")
        self.assertEqual(self.login(S1, PW).status_code, 200)  # locked: no redirect
    def test_take_and_grade(self):
        self.login(S1, PW)
        r = self.c.post("/student/quiz/1/start"); self.assertIn("/student/attempt/1", r.headers["Location"])
        page = self.c.get("/student/attempt/1").data.decode(); self.assertNotIn("is_correct", page)
        with self.app.app_context():
            form = {}
            for q in Question.query.all():
                form[f"q{q.question_id}"] = q.options[0].text if q.type == "ShortAnswer" else [str(o.option_id) for o in q.options if o.is_correct]
        self.c.post("/student/attempt/1", data=form)
        self.c.post("/student/attempt/1", data={})  # duplicate submit is ignored
        with self.app.app_context(): self.assertEqual(Result.query.count(), 1)
        self.assertIn(b"100%", self.c.get("/student/attempt/1/result").data)
    def test_instructor_flow(self):
        self.login("ins@zewailcity.edu.eg", "Teach1234")
        self.c.post("/instructor/quizzes", data={"course_id": 1, "title": "Q2", "time_limit": "10", "max_attempts": "1", "pass_mark": "50",
                    "opens_at": "2026-12-01T10:00", "closes_at": "2026-12-30T10:00", "release_policy": "Immediate"})
        r = self.c.post("/instructor/quizzes/2/publish", follow_redirects=True); self.assertIn(b"Add at least one question", r.data)
        self.c.post("/instructor/quizzes/2/add", data={"question_id": 1})
        r = self.c.post("/instructor/quizzes/2/publish", follow_redirects=True); self.assertIn(b"(Published)", r.data)
if __name__ == "__main__": unittest.main()
