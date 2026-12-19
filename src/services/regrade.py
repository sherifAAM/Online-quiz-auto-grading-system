from models import db, Attempt, QuizQuestion, AnswerOption
from services import grading, audit

def key_text(q):
    return "; ".join(f"{o.text}={'correct' if o.is_correct else 'wrong'}" for o in q.options)

def validate(q, correct_ids, accepted, points):  # same rules as FR-07
    errs = []
    if points <= 0: errs.append("Points must be greater than 0.")
    if q.type == "ShortAnswer":
        if not 1 <= len(accepted) <= 5: errs.append("Short answer needs 1 to 5 accepted answers.")
    else:
        ids = {o.option_id for o in q.options}
        if not correct_ids or not correct_ids <= ids: errs.append("Select at least one correct option.")
        if q.type in ("SingleChoice", "TrueFalse") and len(correct_ids) != 1: errs.append("This question type needs exactly one correct option.")
    return errs

def changes(q, qq, correct_ids, accepted, points):  # (key changed, points changed)
    if q.type == "ShortAnswer": key = [o.text.strip().lower() for o in q.options] != [a.lower() for a in accepted]
    else: key = {o.option_id for o in q.options if o.is_correct} != set(correct_ids)
    return key, float(points) != float(qq.points)

def affected(q, qq, key_changed):  # graded attempts that must be re-evaluated
    base = db.session.query(Attempt).join(QuizQuestion, QuizQuestion.quiz_id == Attempt.quiz_id).filter(
        QuizQuestion.question_id == q.question_id, Attempt.status == "Graded")
    return (base if key_changed else base.filter(Attempt.quiz_id == qq.quiz_id)).all()

def apply(q, qq, correct_ids, accepted, points, user_id):
    """All-or-nothing: the caller commits on success and rolls back on any exception (FR-21)."""
    key_changed, pts_changed = changes(q, qq, correct_ids, accepted, points)
    old_key, old_pts = key_text(q), float(qq.points)
    if key_changed:
        if q.type == "ShortAnswer":
            q.options = [AnswerOption(text=t, is_correct=True, display_order=i) for i, t in enumerate(accepted)]
        else:
            for o in q.options: o.is_correct = o.option_id in correct_ids
    if pts_changed: qq.points = points
    db.session.flush()
    rows = affected(q, qq, key_changed)
    for a in rows: grading.regrade(a)
    audit.record("KEY_CORRECTED", user_id, "question", q.question_id, f"old: {old_key}, points {old_pts} | new: {key_text(q)}, points {points}")
    audit.record("REGRADED", user_id, "question", q.question_id, f"{len(rows)} attempts")
    return len(rows)
