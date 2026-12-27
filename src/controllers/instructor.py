import random, secrets
from flask import Blueprint, render_template, request, redirect, url_for, flash, g
from models import db, User, Course, Enrollment, QuestionBank, Question, AnswerOption, Quiz, QuizQuestion, Attempt, Result, now
from services.access import role_required, deny
from services import audit, content

bp = Blueprint("instr", __name__, url_prefix="/instructor")
PER_PAGE = 20

def my_quiz(qid):
    q = db.get_or_404(Quiz, qid)
    if q.course.instructor_id != g.user.user_id: deny(g.user, "quiz owned by another instructor")
    return q

def my_course(cid):
    c = db.get_or_404(Course, cid)
    if c.instructor_id != g.user.user_id: deny(g.user, "course owned by another instructor")
    return c

def my_question(qid):
    q = db.get_or_404(Question, qid)
    if q.bank.instructor_id != g.user.user_id: deny(g.user, "question owned by another instructor")
    return q

def my_bank(bid):
    b = db.get_or_404(QuestionBank, bid)
    if b.instructor_id != g.user.user_id: deny(g.user, "bank owned by another instructor")
    return b

def my_banks(): return QuestionBank.query.filter_by(instructor_id=g.user.user_id).all()

def question_locked(q):  # FR-07: a question used in a published quiz is locked
    return QuizQuestion.query.join(Quiz).filter(QuizQuestion.question_id == q.question_id, Quiz.status == "Published").count() > 0

def my_questions():
    return Question.query.join(QuestionBank).filter(QuestionBank.instructor_id == g.user.user_id, Question.status == "Active").all()

def back(endpoint, **k): return redirect(url_for(endpoint, **k))

@bp.route("/")
@role_required("Instructor")
def dashboard():
    uid = g.user.user_id
    return render_template("instructor.html", courses=Course.query.filter_by(instructor_id=uid).all(),
                           quizzes=Quiz.query.join(Course).filter(Course.instructor_id == uid).all())
