from datetime import datetime
FMT = "%Y-%m-%dT%H:%M"

def parse_question(f):  # FR-07 validation
    errs, t, text = [], f.get("type"), f.get("text", "").strip()
    lines = [l.strip() for l in f.get("options", "").splitlines() if l.strip()]
    corr = [c.strip() for c in f.get("correct", "").split(",") if c.strip()]
    try: pts = float(f.get("points", ""))
    except ValueError: pts = 0
    if pts <= 0: errs.append("Points must be greater than 0.")
    if not text: errs.append("Question text is required.")
    opts = []
    if t == "TrueFalse":
        c = corr[0].lower() if corr else ""
        if c not in ("true", "false"): errs.append("Correct answer must be True or False.")
        opts = [("True", c == "true"), ("False", c == "false")]
    elif t in ("SingleChoice", "MultipleSelect"):
        lo, hi = (2, 6) if t == "SingleChoice" else (2, 8)
        if not lo <= len(lines) <= hi: errs.append(f"{t} needs {lo} to {hi} options, one per line.")
        try: idx = {int(c) for c in corr}
        except ValueError: idx = set()
        if not idx or not idx <= set(range(1, len(lines) + 1)) or (t == "SingleChoice" and len(idx) != 1):
            errs.append("Correct answer numbers are invalid (single choice needs exactly one).")
        opts = [(l, i + 1 in idx) for i, l in enumerate(lines)]
    elif t == "ShortAnswer":
        if not 1 <= len(lines) <= 5: errs.append("Short answer needs 1 to 5 accepted answers, one per line.")
        opts = [(l, True) for l in lines]
    else:
        errs.append("Choose a question type.")
    return errs, t, text, pts, opts

def parse_quiz(f):  # FR-08: all errors reported together, nothing saved
    errs = []
    title = f.get("title", "").strip()
    if not title: errs.append("Title is required.")
    def num(k, lo, hi, label, cast=int):
        try: v = cast(f.get(k, ""))
        except ValueError: v = None
        if v is None or not lo <= v <= hi: errs.append(f"{label} must be between {lo} and {hi}."); return None
        return v
    tl, ma, pm = num("time_limit", 1, 300, "Time limit"), num("max_attempts", 1, 10, "Max attempts"), num("pass_mark", 0, 100, "Pass mark", float)
    try: o, c = datetime.strptime(f.get("opens_at", ""), FMT), datetime.strptime(f.get("closes_at", ""), FMT)
    except ValueError: o = c = None; errs.append("Opening and closing date/time are required.")
    if o and c and c <= o: errs.append("Closing time must be after opening time.")
    policy = f.get("release_policy", "Immediate")
    if policy not in ("Immediate", "AfterClose", "Manual"): errs.append("Invalid release policy.")
    return errs, dict(title=title, instructions=f.get("instructions", ""), time_limit_minutes=tl, max_attempts=ma, pass_mark=pm,
                      opens_at=o, closes_at=c, shuffle=bool(f.get("shuffle")), release_policy=policy)

def publish_errors(quiz):  # FR-10
    errs = []
    if not quiz.quiz_questions: errs.append("Add at least one question.")
    if sum(qq.points for qq in quiz.quiz_questions) <= 0: errs.append("Total points must be greater than zero.")
    if quiz.opens_at >= quiz.closes_at: errs.append("Opening time must be before closing time.")
    if quiz.course.status != "Active": errs.append("The course is archived.")
    return errs
