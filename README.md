# OQAS: Online Quiz & Auto-Grading System (CSAI 203, Phase 4 prototype)

Flask + Jinja2 + SQLAlchemy, MVC. Models: `src/models`, business rules: `src/services`, controllers: `src/controllers`, views: `src/views/templates`.

## Run
```
pip install -r deployment/requirements.txt
cd src
flask --app app seed        # creates tables + demo data (SQLite by default)
flask --app app run
```
MySQL 8: create a database, load `src/database/schema.sql` then `seed.sql`, set `DATABASE_URL` (see `deployment/.env.example`).
Demo logins: `admin@`, `ins@`, `s1@`, `s2@` + `zewailcity.edu.eg` (passwords Admin1234 / Teach1234 / Study1234). Enrollment key: `CSAI203KEY` (s2 can enroll).
Tests: `python -m unittest discover tests`

## FR status (fill the report from this)
| FR | Status | Where |
|---|---|---|
| FR-01 Registration | Done | controllers/auth.py `register` |
| FR-02 Authentication, sessions | Done (30-min inactivity, 5-try lock, generic error, no-store) | controllers/auth.py `login` |
| FR-03 RBAC | Done (role + ownership checks, denials audited) | services/access.py |
| FR-05 Courses and enrollment | Partial: create/archive/enroll done; roster view/removal left | controllers/instructor.py, student.py |
| FR-07 Question authoring | Done (4 types); edit/lock-after-publish left | services/content.py |
| FR-08 Quiz configuration | Done | services/content.py `parse_quiz` |
| FR-09 Composition | Partial: add/remove/position/points done; preview left | controllers/instructor.py |
| FR-10 Publish | Done (checks + audit); unpublish rules left | services/content.py |
| FR-12 Quiz listing | Partial: statuses, attempts used; times shown in UTC, not local | controllers/student.py `dashboard` |
| FR-13 Attempt start/resume | Done | services/attempts.py `start` |
| FR-16 Submission | Done (idempotent, auto-submit past deadline, applied on next request) | services/attempts.py `submit` |
| FR-17 Auto-grading | Done (Strategy per type, best attempt) | services/grading.py |
Left for final: FR-04, 06, 11 (partly), 14 (scheduler), 15 (auto-save), 18-22.
Deviations from Phase 3: werkzeug password hashing instead of bcrypt; auto-submit is lazy (no APScheduler yet).
