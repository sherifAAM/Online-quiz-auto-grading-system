from models import Result, now

class Strategy:
    def correct(self, q, ans): raise NotImplementedError

class ChoiceStrategy(Strategy):  # all-or-nothing on the exact set of correct options
    def correct(self, q, ans):
        want = {o.option_id for o in q.options if o.is_correct}
        return ans is not None and {s.option_id for s in ans.selections} == want

class SingleChoiceStrategy(ChoiceStrategy): pass
class TrueFalseStrategy(ChoiceStrategy): pass
class MultipleSelectStrategy(ChoiceStrategy): pass

class ShortAnswerStrategy(Strategy):
    def correct(self, q, ans):
        t = (ans.response_text or "").strip().lower() if ans else ""
        return bool(t) and t in {o.text.strip().lower() for o in q.options}

STRATEGIES = {"SingleChoice": SingleChoiceStrategy, "MultipleSelect": MultipleSelectStrategy,
              "TrueFalse": TrueFalseStrategy, "ShortAnswer": ShortAnswerStrategy}

def grade(attempt):  # FR-17
    answers = {a.question_id: a for a in attempt.answers}
    total = maxp = 0
    for qq in attempt.quiz.quiz_questions:
        maxp += qq.points
        a = answers.get(qq.question_id)
        ok = STRATEGIES[qq.question.type]().correct(qq.question, a)
        if a:
            a.is_correct, a.points_awarded = ok, (qq.points if ok else 0)
        total += qq.points if ok else 0
    pct = round(100 * total / maxp, 2) if maxp else 0
    attempt.result = Result(total_score=total, percentage=pct, passed=pct >= attempt.quiz.pass_mark,
                            grading_status="Graded", graded_at=now())
    attempt.status = "Graded"
