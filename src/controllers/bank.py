# Question banks (FR-06) and questions (FR-07): routes of the instructor blueprint, kept in their own module.
import random, secrets
from flask import render_template, request, redirect, url_for, flash, g
from models import db, User, Course, Enrollment, QuestionBank, Question, AnswerOption, Quiz, QuizQuestion, Attempt, Result, now
from services.access import role_required, deny
from services import audit, content
from controllers.instructor import bp, PER_PAGE, my_quiz, my_course, my_question, my_bank, my_banks, my_questions, question_locked, back

@bp.route("/questions")
@role_required("Instructor")
def questions():
    f = request.args
    qs = Question.query.join(QuestionBank).filter(QuestionBank.instructor_id == g.user.user_id)
    if f.get("q"): qs = qs.filter(Question.text.ilike("%" + f["q"] + "%"))
    if f.get("type"): qs = qs.filter(Question.type == f["type"])
    if f.get("tag"): qs = qs.filter(Question.tags.ilike("%" + f["tag"] + "%"))
    if f.get("status"): qs = qs.filter(Question.status == f["status"])
    if f.get("bank_id", type=int): qs = qs.filter(Question.bank_id == f.get("bank_id", type=int))
    page, total = max(1, f.get("page", 1, type=int)), qs.count()
    items = qs.order_by(Question.question_id.desc()).offset((page - 1) * PER_PAGE).limit(PER_PAGE).all()
    args = {k: v for k, v in f.items() if k != "page"}
    return render_template("questions.html", items=items, banks=my_banks(), page=page, total=total, args=args,
                           pages=max(1, -(-total // PER_PAGE)), locked={q.question_id: question_locked(q) for q in items})

@bp.post("/banks")
@role_required("Instructor")
def add_bank():
    name = request.form.get("name", "").strip()
    if name: db.session.add(QuestionBank(instructor_id=g.user.user_id, name=name)); db.session.commit()
    else: flash("Bank name is required.")
    return back("instr.questions")

@bp.post("/banks/<int:bid>/rename")
@role_required("Instructor")
def rename_bank(bid):
    b, name = my_bank(bid), request.form.get("name", "").strip()
    if name: b.name = name; db.session.commit()
    return back("instr.questions")

@bp.post("/banks/<int:bid>/delete")
@role_required("Instructor")
def delete_bank(bid):
    b = my_bank(bid)
    qs = Question.query.filter_by(bank_id=bid).all()
    if any(QuizQuestion.query.filter_by(question_id=q.question_id).count() for q in qs):
        for q in qs: q.status = "Archived"
        flash("Some questions are used in quizzes, so the bank was kept and its questions were archived instead.")
    else:
        for q in qs: db.session.delete(q)
        db.session.delete(b)
    db.session.commit()
    return back("instr.questions")

@bp.post("/questions")
@role_required("Instructor")
def add_question():
    errs, t, text, pts, opts = content.parse_question(request.form)
    bid = request.form.get("bank_id", type=int)
    bank = my_bank(bid) if bid else (QuestionBank.query.filter_by(instructor_id=g.user.user_id).first())
    if errs:
        for e in errs: flash(e)
    else:
        if not bank: bank = QuestionBank(instructor_id=g.user.user_id, name="Default bank"); db.session.add(bank)
        db.session.add(Question(bank=bank, type=t, text=text, default_points=pts, explanation=request.form.get("explanation", ""),
                                tags=request.form.get("tags", "").strip(),
                                options=[AnswerOption(text=o, is_correct=c, display_order=i) for i, (o, c) in enumerate(opts)]))
        db.session.commit()
    return back("instr.questions")

@bp.route("/questions/<int:qid>/edit", methods=["GET", "POST"])
@role_required("Instructor")
def edit_question(qid):
    q, locked = my_question(qid), None
    locked = question_locked(q)
    if request.method == "POST":
        if locked: flash("This question is used in a published quiz, so its text and options are locked. Use Correct answer key on the quiz page.")
        else:
            errs, t, text, pts, opts = content.parse_question(request.form)
            if errs:
                for e in errs: flash(e)
            else:
                q.type, q.text, q.default_points, q.tags = t, text, pts, request.form.get("tags", "").strip()
                q.explanation = request.form.get("explanation", "")
                q.options = [AnswerOption(text=o, is_correct=c, display_order=i) for i, (o, c) in enumerate(opts)]
                db.session.commit(); return back("instr.questions")
        return back("instr.edit_question", qid=qid)
    corr = ", ".join(str(i + 1) for i, o in enumerate(q.options) if o.is_correct)
    if q.type == "TrueFalse": corr = next((o.text for o in q.options if o.is_correct), "")
    qv = dict(type=q.type, text=q.text, points=q.default_points, tags=q.tags or "", explanation=q.explanation or "",
              options="\n".join(o.text for o in q.options), correct="" if q.type == "ShortAnswer" else corr)
    return render_template("question_edit.html", q=q, qv=qv, locked=locked)

@bp.post("/questions/<int:qid>/archive")
@role_required("Instructor")
def archive_question(qid):
    my_question(qid).status = "Archived"; db.session.commit()
    return back("instr.questions")

