from datetime import datetime, timezone
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()
C, I, S, D, FK = db.Column, db.Integer, db.String, db.DateTime, db.ForeignKey
def N(p, s): return db.Numeric(p, s, asdecimal=False)
def now(): return datetime.now(timezone.utc).replace(tzinfo=None)  # server clock, UTC

class User(db.Model):
    __tablename__ = "users"
    user_id = C(I, primary_key=True)
    full_name = C(S(120), nullable=False)
    email = C(S(160), nullable=False, unique=True)
    password_hash = C(S(255), nullable=False)
    role = C(S(15), nullable=False)  # Student | Instructor | Administrator
    status = C(S(10), nullable=False, default="Active")
    student_number = C(S(20)); department = C(S(80))
    failed_logins = C(I, nullable=False, default=0)
    must_change_password = C(db.Boolean, nullable=False, default=False)
    locked_until = C(D); created_at = C(D, nullable=False, default=now); last_login_at = C(D)
    def is_locked(self): return bool(self.locked_until and self.locked_until > now())

class Course(db.Model):
    __tablename__ = "courses"
    course_id = C(I, primary_key=True)
    instructor_id = C(I, FK("users.user_id"), nullable=False)
    code = C(S(20), nullable=False); title = C(S(160), nullable=False)
    enrollment_key = C(S(40), nullable=False, unique=True)
    status = C(S(10), nullable=False, default="Active")

class Enrollment(db.Model):
    __tablename__ = "enrollments"
    __table_args__ = (db.UniqueConstraint("student_id", "course_id"),)
    enrollment_id = C(I, primary_key=True)
    student_id = C(I, FK("users.user_id"), nullable=False)
    course_id = C(I, FK("courses.course_id"), nullable=False)
    enrolled_at = C(D, nullable=False, default=now)
    status = C(S(10), nullable=False, default="Active")
    course = db.relationship("Course")

class QuestionBank(db.Model):
    __tablename__ = "question_banks"
    bank_id = C(I, primary_key=True)
    instructor_id = C(I, FK("users.user_id"), nullable=False)
    name = C(S(120), nullable=False); description = C(S(400))

class Question(db.Model):
    __tablename__ = "questions"
    question_id = C(I, primary_key=True)
    bank_id = C(I, FK("question_banks.bank_id"), nullable=False)
    type = C(S(15), nullable=False)  # SingleChoice | MultipleSelect | TrueFalse | ShortAnswer
    text = C(db.Text, nullable=False)
    default_points = C(N(6, 2), nullable=False)
    explanation = C(db.Text); status = C(S(10), nullable=False, default="Active"); tags = C(S(200))
    bank = db.relationship("QuestionBank")
    options = db.relationship("AnswerOption", backref="question", order_by="AnswerOption.display_order", cascade="all, delete-orphan")

class AnswerOption(db.Model):
    __tablename__ = "answer_options"
    option_id = C(I, primary_key=True)
    question_id = C(I, FK("questions.question_id"), nullable=False)
    text = C(S(500), nullable=False); is_correct = C(db.Boolean, nullable=False, default=False)
    display_order = C(I, nullable=False)

class Quiz(db.Model):
    __tablename__ = "quizzes"
    __table_args__ = (db.CheckConstraint("closes_at > opens_at"), db.CheckConstraint("time_limit_minutes BETWEEN 1 AND 300"),
                      db.CheckConstraint("max_attempts BETWEEN 1 AND 10"))
    quiz_id = C(I, primary_key=True)
    course_id = C(I, FK("courses.course_id"), nullable=False)
    title = C(S(160), nullable=False); instructions = C(db.Text)
    time_limit_minutes = C(I, nullable=False); max_attempts = C(I, nullable=False)
    opens_at = C(D, nullable=False); closes_at = C(D, nullable=False)
    pass_mark = C(N(5, 2), nullable=False); shuffle = C(db.Boolean, nullable=False, default=False)
    release_policy = C(S(10), nullable=False, default="Immediate"); status = C(S(10), nullable=False, default="Draft")
    course = db.relationship("Course", backref="quizzes")
    quiz_questions = db.relationship("QuizQuestion", backref="quiz", order_by="QuizQuestion.position", cascade="all, delete-orphan")

class QuizQuestion(db.Model):
    __tablename__ = "quiz_questions"
    quiz_id = C(I, FK("quizzes.quiz_id"), primary_key=True)
    question_id = C(I, FK("questions.question_id"), primary_key=True)
    position = C(I, nullable=False); points = C(N(6, 2), nullable=False)
    question = db.relationship("Question")

class Attempt(db.Model):
    __tablename__ = "attempts"
    __table_args__ = (db.UniqueConstraint("quiz_id", "student_id", "attempt_number"),)
    attempt_id = C(I, primary_key=True)
    quiz_id = C(I, FK("quizzes.quiz_id"), nullable=False); student_id = C(I, FK("users.user_id"), nullable=False)
    attempt_number = C(I, nullable=False)
    started_at = C(D, nullable=False); expires_at = C(D, nullable=False); submitted_at = C(D)
    submission_type = C(S(10)); status = C(S(12), nullable=False, default="InProgress"); question_order = C(db.Text)
    quiz = db.relationship("Quiz")
    answers = db.relationship("Answer", backref="attempt", cascade="all, delete-orphan")
    result = db.relationship("Result", backref="attempt", uselist=False, cascade="all, delete-orphan")

class Answer(db.Model):
    __tablename__ = "answers"
    __table_args__ = (db.UniqueConstraint("attempt_id", "question_id"),)
    answer_id = C(I, primary_key=True)
    attempt_id = C(I, FK("attempts.attempt_id"), nullable=False); question_id = C(I, FK("questions.question_id"), nullable=False)
    response_text = C(db.Text); is_correct = C(db.Boolean); points_awarded = C(N(6, 2))
    saved_at = C(D, nullable=False, default=now)
    selections = db.relationship("AnswerSelection", cascade="all, delete-orphan")

class AnswerSelection(db.Model):
    __tablename__ = "answer_selections"
    answer_id = C(I, FK("answers.answer_id"), primary_key=True)
    option_id = C(I, FK("answer_options.option_id"), primary_key=True)

class Result(db.Model):
    __tablename__ = "results"
    result_id = C(I, primary_key=True)
    attempt_id = C(I, FK("attempts.attempt_id"), nullable=False, unique=True)  # one result per attempt (NFR-04)
    total_score = C(N(7, 2), nullable=False); percentage = C(N(5, 2), nullable=False)
    passed = C(db.Boolean, nullable=False); grading_status = C(S(10), nullable=False)
    graded_at = C(D, nullable=False); released_at = C(D)
    released_manually = C(db.Boolean, nullable=False, default=False)

class AuditLog(db.Model):
    __tablename__ = "audit_log"
    entry_id = C(I, primary_key=True)
    timestamp = C(D, nullable=False, default=now); user_id = C(I, FK("users.user_id"))
    action = C(S(40), nullable=False); target_type = C(S(40)); target_id = C(I); details = C(db.Text)
