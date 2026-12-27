# Courses and enrollment (FR-05): routes of the instructor blueprint, kept in their own module.
import random, secrets
from flask import render_template, request, redirect, url_for, flash, g
from models import db, User, Course, Enrollment, QuestionBank, Question, AnswerOption, Quiz, QuizQuestion, Attempt, Result, now
from services.access import role_required, deny
from services import audit, content
from controllers.instructor import bp, PER_PAGE, my_quiz, my_course, my_question, my_bank, my_banks, my_questions, question_locked, back

@bp.post("/courses")
@role_required("Instructor")
def add_course():
    code, title = request.form.get("code", "").strip(), request.form.get("title", "").strip()
    if not code or not title: flash("Course code and title are required.")
    else:
        db.session.add(Course(instructor_id=g.user.user_id, code=code, title=title, enrollment_key=secrets.token_hex(4).upper()))
        db.session.commit()
    return back("instr.dashboard")

@bp.post("/courses/<int:cid>/edit")
@role_required("Instructor")
def edit_course(cid):
    c = my_course(cid)
    code, title = request.form.get("code", "").strip(), request.form.get("title", "").strip()
    if code and title: c.code, c.title = code, title; db.session.commit()
    else: flash("Course code and title are required.")
    return back("instr.dashboard")

@bp.post("/courses/<int:cid>/archive")
@role_required("Instructor")
def archive_course(cid):
    my_course(cid).status = "Archived"; db.session.commit()
    return back("instr.dashboard")

@bp.route("/courses/<int:cid>/roster")
@role_required("Instructor")
def roster(cid):
    c = my_course(cid)
    rows = [(e, db.session.get(User, e.student_id)) for e in Enrollment.query.filter_by(course_id=cid).all()]
    return render_template("roster.html", course=c, rows=rows)

@bp.post("/courses/<int:cid>/roster/<int:eid>/remove")  # removal keeps attempts, blocks future ones
@role_required("Instructor")
def remove_student(cid, eid):
    my_course(cid)
    e = Enrollment.query.filter_by(enrollment_id=eid, course_id=cid).first_or_404()
    e.status = "Removed"; audit.record("STUDENT_REMOVED", g.user.user_id, "enrollment", eid); db.session.commit()
    return back("instr.roster", cid=cid)

