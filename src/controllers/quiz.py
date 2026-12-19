# Quizzes: composition, publishing, release (FR-08 to FR-11): routes of the instructor blueprint, kept in their own module.
import random, secrets
from flask import render_template, request, redirect, url_for, flash, g
from models import db, User, Course, Enrollment, QuestionBank, Question, AnswerOption, Quiz, QuizQuestion, Attempt, Result, now
from services.access import role_required, deny
from services import audit, content
from controllers.instructor import bp, PER_PAGE, my_quiz, my_course, my_question, my_bank, my_banks, my_questions, question_locked, back

@bp.post("/quizzes")
@role_required("Instructor")
def add_quiz():
    c = db.session.get(Course, request.form.get("course_id", type=int) or 0)
    if not c or c.instructor_id != g.user.user_id or c.status != "Active":
        flash("Choose one of your active courses."); return back("instr.dashboard")
    errs, data = content.parse_quiz(request.form)
    if errs:
        for e in errs: flash(e)
        return back("instr.dashboard")
    quiz = Quiz(course=c, status="Draft", **data); db.session.add(quiz); db.session.commit()
    return back("instr.edit_quiz", qid=quiz.quiz_id)

@bp.route("/quizzes/<int:qid>")
@role_required("Instructor")
def edit_quiz(qid):
    quiz = my_quiz(qid)
    used = {qq.question_id for qq in quiz.quiz_questions}
    return render_template("quiz_edit.html", quiz=quiz, available=[q for q in my_questions() if q.question_id not in used],
                           total=sum(qq.points for qq in quiz.quiz_questions),
                           has_attempts=Attempt.query.filter_by(quiz_id=qid).count() > 0)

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
    return back("instr.edit_quiz", qid=qid)

@bp.post("/quizzes/<int:qid>/remove/<int:question_id>")
@role_required("Instructor")
def remove_from_quiz(qid, question_id):
    if my_quiz(qid).status == "Draft":
        QuizQuestion.query.filter_by(quiz_id=qid, question_id=question_id).delete(); db.session.commit()
    return back("instr.edit_quiz", qid=qid)

@bp.route("/quizzes/<int:qid>/preview")  # FR-09: nothing is recorded
@role_required("Instructor")
def preview(qid):
    quiz = my_quiz(qid)
    if not quiz.quiz_questions: flash("Add at least one question to preview."); return back("instr.edit_quiz", qid=qid)
    qqs = random.sample(list(quiz.quiz_questions), len(quiz.quiz_questions)) if quiz.shuffle else list(quiz.quiz_questions)
    return render_template("take.html", quiz=quiz, qqs=qqs, remaining=quiz.time_limit_minutes * 60, preview=True, save_url=None)

@bp.post("/quizzes/<int:qid>/publish")
@role_required("Instructor")
def publish(qid):
    quiz = my_quiz(qid)
    errs = content.publish_errors(quiz) if quiz.status == "Draft" else ["Quiz is already published."]
    if errs:
        for e in errs: flash(e)
    else:
        quiz.status = "Published"; audit.record("QUIZ_PUBLISHED", g.user.user_id, "quiz", qid); db.session.commit()
    return back("instr.edit_quiz", qid=qid)

@bp.post("/quizzes/<int:qid>/unpublish")
@role_required("Instructor")
def unpublish(qid):
    quiz = my_quiz(qid)
    if quiz.status != "Published": flash("Quiz is not published.")
    elif Attempt.query.filter_by(quiz_id=qid).count(): flash("A quiz with attempts cannot be unpublished.")
    else:
        quiz.status = "Draft"; audit.record("QUIZ_UNPUBLISHED", g.user.user_id, "quiz", qid); db.session.commit()
    return back("instr.edit_quiz", qid=qid)

@bp.post("/quizzes/<int:qid>/extend")  # after attempts exist only the closing time (extension) can change
@role_required("Instructor")
def extend(qid):
    quiz = my_quiz(qid)
    try: new = content.datetime.strptime(request.form.get("closes_at", ""), content.FMT)
    except ValueError: new = None
    if not new or new <= quiz.closes_at: flash("The new closing time must be later than the current one.")
    else:
        audit.record("QUIZ_EXTENDED", g.user.user_id, "quiz", qid, f"{quiz.closes_at} -> {new}"); quiz.closes_at = new; db.session.commit()
    return back("instr.edit_quiz", qid=qid)

@bp.post("/quizzes/<int:qid>/policy")  # FR-11
@role_required("Instructor")
def policy(qid):
    quiz, p = my_quiz(qid), request.form.get("release_policy")
    if p not in ("Immediate", "AfterClose", "Manual"): flash("Invalid release policy.")
    else:
        audit.record("RELEASE_POLICY_CHANGED", g.user.user_id, "quiz", qid, f"{quiz.release_policy} -> {p}"); quiz.release_policy = p; db.session.commit()
    return back("instr.edit_quiz", qid=qid)

@bp.post("/quizzes/<int:qid>/release")  # FR-11: manual release at any time
@role_required("Instructor")
def release(qid):
    my_quiz(qid); t, n = now(), 0
    for r in Result.query.join(Attempt).filter(Attempt.quiz_id == qid).all():
        r.released_manually = True
        if r.released_at is None: r.released_at = t
        n += 1
    audit.record("RESULTS_RELEASED", g.user.user_id, "quiz", qid, f"{n} results"); db.session.commit()
    flash(f"Released {n} results."); return back("instr.edit_quiz", qid=qid)
