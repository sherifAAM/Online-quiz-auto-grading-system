import random
from models import db, Attempt, Answer, AnswerSelection, now
from services import grading, timer

def start(quiz, student):  # FR-13; returns (attempt, reason)
    prior = Attempt.query.filter_by(quiz_id=quiz.quiz_id, student_id=student.user_id).order_by(Attempt.attempt_number).all()
    for a in prior:
        if a.status == "InProgress":
            if timer.past_deadline(a): submit(a, None, "Automatic")
            else: return a, None  # resume with the same deadline
    if len(prior) >= quiz.max_attempts: return None, "No attempts left."
    t = now()
    if quiz.status != "Published" or t < quiz.opens_at: return None, "Quiz is not open yet."
    if t > quiz.closes_at: return None, "Quiz is closed."
    ids = [qq.question_id for qq in quiz.quiz_questions]
    if quiz.shuffle: random.shuffle(ids)
    a = Attempt(quiz_id=quiz.quiz_id, student_id=student.user_id, attempt_number=len(prior) + 1, started_at=t,
                expires_at=timer.deadline(t, quiz.time_limit_minutes, quiz.closes_at), question_order=",".join(map(str, ids)))
    db.session.add(a); db.session.commit()
    return a, None

def save_answers(attempt, form):
    for qq in attempt.quiz.quiz_questions:
        q, key = qq.question, f"q{qq.question_id}"
        if q.type == "ShortAnswer":
            if form.get(key, "").strip(): attempt.answers.append(Answer(question_id=q.question_id, response_text=form[key].strip()))
        else:
            valid = {str(o.option_id) for o in q.options}
            chosen = [v for v in form.getlist(key) if v in valid]
            if chosen: attempt.answers.append(Answer(question_id=q.question_id, selections=[AnswerSelection(option_id=int(v)) for v in set(chosen)]))

def submit(attempt, form=None, kind="Manual"):  # FR-16, idempotent
    if attempt.status != "InProgress": return attempt
    if form is not None: save_answers(attempt, form)
    attempt.submitted_at, attempt.submission_type, attempt.status = now(), kind, "Submitted"
    grading.grade(attempt)
    db.session.commit()
    return attempt
