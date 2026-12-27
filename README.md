# OQAS: Online Quiz & Auto-Grading System

CSAI 203, Fall 2026, Zewail City. Team members: Sherif Awny (202101356), Abdelrahman Ashraf (202201176), Youssef Ali (202301216), Yasser Zaher (202201077).

A Flask (MVC) web app where instructors build question banks and timed quizzes, students take them with server-enforced timing and instant auto-grading, and administrators manage accounts and review an audit log.

## Run it
**Locally (SQLite):**
```
pip install -r deployment/requirements.txt
cd src && flask --app app seed && flask --app app run
```
**Docker:** `docker build -t oqas . && docker run -p 8000:8000 -e SECRET_KEY=change-me -v oqas-data:/data oqas` then open http://localhost:8000
**MySQL 8:** create a database, load `src/database/schema.sql` (and `seed.sql` for demo data), set `DATABASE_URL` as in `deployment/.env.example`.
**Tests:** `pip install -r deployment/requirements-dev.txt && pytest tests --cov=src`

Demo logins (password in brackets): `admin@zewailcity.edu.eg` (Admin1234), `ins@zewailcity.edu.eg` (Teach1234), `s1@zewailcity.edu.eg` and `s2@zewailcity.edu.eg` (Study1234). Enrollment key: `CSAI203KEY`.

## Structure (MVC)
`src/models` (entities) · `src/services` (business rules: grading strategies, timer, access control, audit, regrade, results) · `src/controllers` (routes, one blueprint per area) · `src/views/templates` (Jinja2 views) · `src/database` (schema.sql, seed.sql, seed.py) · `tests` · `deployment` · `docs` (SRS, design, reports) · `Dockerfile` · `.github/workflows/ci.yml`

## Functional requirements
| FR | Feature | Where |
|---|---|---|
| 01 | Student registration | controllers/auth.py |
| 02 | Login, lockout, 30-min session | controllers/auth.py, config.py |
| 03 | Role and ownership checks, audited denials | services/access.py |
| 04 | Admin user management, temporary passwords | controllers/admin.py |
| 05 | Courses, enrollment key, roster, removal | controllers/course.py |
| 06 | Question banks, search, pagination, archive-on-delete | controllers/bank.py |
| 07 | Question authoring (4 types), edit, lock after publish | controllers/bank.py, services/content.py |
| 08 | Quiz configuration | controllers/quiz.py, services/content.py |
| 09 | Composition (position, points), preview | controllers/quiz.py |
| 10 | Publish checks, unpublish, extend closing time | controllers/quiz.py |
| 11 | Release policies, manual release | services/results.py, controllers/quiz.py |
| 12 | Quiz list, local time zone display | controllers/student.py |
| 13 | Start or resume an attempt | services/attempts.py |
| 14 | Server timer, 5 and 1 minute warnings, scheduled auto-submit | services/timer.py, app.py |
| 15 | Auto-save every change and every 30 s, navigator, flags | controllers/student.py, take.html |
| 16 | Submit (idempotent) and auto-submit | services/attempts.py |
| 17 | Auto-grading (Strategy per question type) | services/grading.py |
| 18 | Results history and per-question review | services/results.py |
| 19 | Grade report, sort, filter, CSV export | controllers/report.py |
| 20 | Grade distribution histogram | controllers/report.py |
| 21 | Answer-key correction and transactional regrade | services/regrade.py |
| 22 | Audit log, filters, activity report | controllers/admin.py |

Known gaps: the FR-01 rule about repeated words in an email is not implemented; flagged questions (FR-15) are kept in the browser, not stored; no CSRF tokens (SameSite cookies only).
