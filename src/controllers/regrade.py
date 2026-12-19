from flask import Blueprint, render_template, request, redirect, url_for, flash
from models import db, QuizQuestion
from services.access import role_required
from services import regrade
from controllers.instructor import my_quiz

bp = Blueprint("regrade", __name__, url_prefix="/instructor/quizzes/<int:qid>/questions/<int:question_id>")

@bp.route("/key", methods=["GET", "POST"])  # FR-21 (UC-12)
@role_required("Instructor")
def key(qid, question_id):
    from flask import g
    quiz = my_quiz(qid)
    qq = QuizQuestion.query.filter_by(quiz_id=qid, question_id=question_id).first_or_404()
    q = qq.question
    if request.method == "GET": return render_template("key_correction.html", quiz=quiz, qq=qq, q=q, step="edit")
    f = request.form
    correct = {int(v) for v in f.getlist("correct") if v.isdigit()}
    accepted = [l.strip() for l in f.get("accepted", "").splitlines() if l.strip()]
    try: points = float(f.get("points", qq.points))
    except ValueError: points = 0
    errs = regrade.validate(q, correct, accepted, points)
    if errs:
        for e in errs: flash(e)
        return redirect(url_for("regrade.key", qid=qid, question_id=question_id))
    key_changed, pts_changed = regrade.changes(q, qq, correct, accepted, points)
    if not (key_changed or pts_changed):
        flash("Nothing changed."); return redirect(url_for("regrade.key", qid=qid, question_id=question_id))
    if not f.get("confirm"):  # step 1: show how many attempts will be affected and ask for confirmation
        n = len(regrade.affected(q, qq, key_changed))
        return render_template("key_correction.html", quiz=quiz, qq=qq, q=q, step="confirm", n=n,
                               correct=sorted(correct), accepted=accepted, points=points)
    try:
        n = regrade.apply(q, qq, correct, accepted, points, g.user.user_id); db.session.commit()
        flash(f"Answer key corrected. {n} attempts were regraded.")
    except Exception:
        db.session.rollback(); flash("Regrade failed. No scores were changed.")
    return redirect(url_for("instr.edit_quiz", qid=qid))
