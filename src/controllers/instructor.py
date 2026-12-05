import secrets
from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from models import db, Course, QuestionBank, Question, AnswerOption, Quiz, QuizQuestion
from services.access import role_required, deny
from services import audit, content

bp = Blueprint("instr", __name__, url_prefix="/instructor")

def my_quiz(qid):
    q = db.get_or_404(Quiz, qid)
    if q.course.instructor_id != g.user.user_id: deny(g.user, "quiz owned by another instructor")
    return q

def my_questions():
    return Question.query.join(QuestionBank).filter(QuestionBank.instructor_id == g.user.user_id, Question.status == "Active").all()

@bp.route("/")
@role_required("Instructor")
def dashboard():
    uid = g.user.user_id
    return render_template("instructor.html", courses=Course.query.filter_by(instructor_id=uid).all(), questions=my_questions(),
                           quizzes=Quiz.query.join(Course).filter(Course.instructor_id == uid).all())

@bp.post("/courses")  # FR-05
@role_required("Instructor")
def add_course():
    code, title = request.form.get("code", "").strip(), request.form.get("title", "").strip()
    if not code or not title: flash("Course code and title are required.")
    else:
        db.session.add(Course(instructor_id=g.user.user_id, code=code, title=title, enrollment_key=secrets.token_hex(4).upper()))
        db.session.commit()
    return redirect(url_for("instr.dashboard"))

@bp.post("/courses/<int:cid>/archive")
@role_required("Instructor")
def archive_course(cid):
    c = db.get_or_404(Course, cid)
    if c.instructor_id != g.user.user_id: deny(g.user, "course owned by another instructor")
    c.status = "Archived"; db.session.commit()
    return redirect(url_for("instr.dashboard"))

@bp.post("/questions")  # FR-07
@role_required("Instructor")
def add_question():
    errs, t, text, pts, opts = content.parse_question(request.form)
    if errs:
        for e in errs: flash(e)
    else:
        bank = QuestionBank.query.filter_by(instructor_id=g.user.user_id).first()
        if not bank:
            bank = QuestionBank(instructor_id=g.user.user_id, name="Default bank"); db.session.add(bank)
        db.session.add(Question(bank=bank, type=t, text=text, default_points=pts, explanation=request.form.get("explanation", ""),
                                options=[AnswerOption(text=o, is_correct=c, display_order=i) for i, (o, c) in enumerate(opts)]))
        db.session.commit()
    return redirect(url_for("instr.dashboard"))

@bp.post("/quizzes")  # FR-08
@role_required("Instructor")
def add_quiz():
    c = db.session.get(Course, request.form.get("course_id", type=int) or 0)
    if not c or c.instructor_id != g.user.user_id or c.status != "Active":
        flash("Choose one of your active courses."); return redirect(url_for("instr.dashboard"))
    errs, data = content.parse_quiz(request.form)
    if errs:
        for e in errs: flash(e)
        return redirect(url_for("instr.dashboard"))
    quiz = Quiz(course=c, status="Draft", **data); db.session.add(quiz); db.session.commit()
    return redirect(url_for("instr.edit_quiz", qid=quiz.quiz_id))

@bp.route("/quizzes/<int:qid>")  # FR-09
@role_required("Instructor")
def edit_quiz(qid):
    quiz = my_quiz(qid)
    used = {qq.question_id for qq in quiz.quiz_questions}
    return render_template("quiz_edit.html", quiz=quiz, available=[q for q in my_questions() if q.question_id not in used],
                           total=sum(qq.points for qq in quiz.quiz_questions))

@bp.post("/quizzes/<int:qid>/add")
@role_required("Instructor")
def add_to_quiz(qid):
    quiz = my_quiz(qid)
    q = db.session.get(Question, request.form.get("question_id", type=int) or 0)
    try: pts = float(request.form.get("points") or (q.default_points if q else 0))
    except ValueError: pts = 0
    if quiz.status != "Draft": flash("Only draft quizzes can be changed.")
    elif not q or q.bank.instructor_id != g.user.user_id or q.status != "Active": flash("Question not available.")
    elif pts <= 0: flash("Points must be greater than 0.")
    elif any(x.question_id == q.question_id for x in quiz.quiz_questions): flash("Question is already in this quiz.")
    else:
        pos = request.form.get("position", type=int) or len(quiz.quiz_questions) + 1
        quiz.quiz_questions.append(QuizQuestion(question_id=q.question_id, position=pos, points=pts)); db.session.commit()
    return redirect(url_for("instr.edit_quiz", qid=qid))

@bp.post("/quizzes/<int:qid>/remove/<int:question_id>")
@role_required("Instructor")
def remove_from_quiz(qid, question_id):
    quiz = my_quiz(qid)
    if quiz.status == "Draft":
        QuizQuestion.query.filter_by(quiz_id=qid, question_id=question_id).delete(); db.session.commit()
    return redirect(url_for("instr.edit_quiz", qid=qid))

@bp.post("/quizzes/<int:qid>/publish")  # FR-10
@role_required("Instructor")
def publish(qid):
    quiz = my_quiz(qid)
    errs = content.publish_errors(quiz) if quiz.status == "Draft" else ["Quiz is already published."]
    if errs:
        for e in errs: flash(e)
    else:
        quiz.status = "Published"; audit.record("QUIZ_PUBLISHED", g.user.user_id, "quiz", qid); db.session.commit()
    return redirect(url_for("instr.edit_quiz", qid=qid))
