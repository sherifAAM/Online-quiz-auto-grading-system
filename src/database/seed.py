from datetime import timedelta
from werkzeug.security import generate_password_hash as h
from models import (db, now, User, Course, Enrollment, QuestionBank, Question, AnswerOption, Quiz, QuizQuestion)

def seed():
    """Demo data. Logins: admin/ins/s1/s2 @zewailcity.edu.eg with Admin1234 / Teach1234 / Study1234."""
    admin = User(full_name="Admin User", email="admin@zewailcity.edu.eg", password_hash=h("Admin1234"), role="Administrator")
    ins = User(full_name="Dr. Hala", email="ins@zewailcity.edu.eg", password_hash=h("Teach1234"), role="Instructor", department="CSAI")
    s1 = User(full_name="Ali Hassan", email="s1@zewailcity.edu.eg", password_hash=h("Study1234"), role="Student", student_number="202100001")
    s2 = User(full_name="Mona Said", email="s2@zewailcity.edu.eg", password_hash=h("Study1234"), role="Student", student_number="202100002")
    db.session.add_all([admin, ins, s1, s2]); db.session.flush()
    course = Course(instructor_id=ins.user_id, code="CSAI203", title="Introduction to Software Engineering", enrollment_key="CSAI203KEY")
    db.session.add(course); db.session.flush()
    db.session.add(Enrollment(student_id=s1.user_id, course_id=course.course_id))
    bank = QuestionBank(instructor_id=ins.user_id, name="Default bank"); db.session.add(bank)
    def q(t, text, pts, opts):
        x = Question(bank=bank, type=t, text=text, default_points=pts,
                     options=[AnswerOption(text=o, is_correct=c, display_order=i) for i, (o, c) in enumerate(opts)])
        db.session.add(x); return x
    qs = [q("SingleChoice", "Which pattern separates data, UI and request handling?", 2, [("MVC", True), ("Singleton", False), ("Observer", False)]),
          q("MultipleSelect", "Select the non-functional requirements.", 3, [("Performance", True), ("Login", False), ("Security", True), ("Regrading", False)]),
          q("TrueFalse", "A use case diagram shows classes and attributes.", 1, [("True", False), ("False", True)]),
          q("ShortAnswer", "What does SRS stand for?", 2, [("software requirements specification", True)])]
    db.session.flush()
    t = now()
    quiz = Quiz(course_id=course.course_id, title="Quiz 1", instructions="Answer all questions.", time_limit_minutes=30, max_attempts=3,
                opens_at=t - timedelta(days=1), closes_at=t + timedelta(days=180), pass_mark=50, release_policy="Immediate", status="Published")
    quiz.quiz_questions = [QuizQuestion(question_id=x.question_id, position=i + 1, points=x.default_points) for i, x in enumerate(qs)]
    db.session.add(quiz); db.session.commit()
