from datetime import datetime
import math
import os
from pathlib import Path
import secrets

from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from db import get_db, init_app as init_db_app, init_db

DIFFICULTIES = ("Easy", "Medium", "Hard")
OUTCOMES = ("Selected", "Rejected", "Pending", "Withdrew")
SORT_OPTIONS = {
    "newest": ("Newest First", "created_at DESC, id DESC"),
    "oldest": ("Oldest First", "created_at ASC, id ASC"),
    "highest_rated": ("Highest Rated", "rating DESC, created_at DESC"),
    "company_asc": ("Company (A-Z)", "company COLLATE NOCASE ASC, created_at DESC"),
    "difficulty_asc": (
        "Difficulty (Easy to Hard)",
        "CASE difficulty WHEN 'Easy' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END ASC, created_at DESC",
    ),
    "difficulty_desc": (
        "Difficulty (Hard to Easy)",
        "CASE difficulty WHEN 'Hard' THEN 1 WHEN 'Medium' THEN 2 ELSE 3 END ASC, created_at DESC",
    ),
}
PAGE_SIZE = 6


def _validate_experience_form(form_data):
    cleaned = {
        "company": (form_data.get("company") or "").strip(),
        "role": (form_data.get("role") or "").strip(),
        "difficulty": (form_data.get("difficulty") or "").strip(),
        "outcome": (form_data.get("outcome") or "Pending").strip(),
        "rounds": (form_data.get("rounds") or "1").strip(),
        "interview_date": (form_data.get("interview_date") or "").strip(),
        "location": (form_data.get("location") or "").strip(),
        "rating": (form_data.get("rating") or "3").strip(),
        "summary": (form_data.get("summary") or "").strip(),
        "questions": (form_data.get("questions") or "").strip(),
        "tips": (form_data.get("tips") or "").strip(),
        "author": (form_data.get("author") or "").strip(),
    }
    errors = []

    if not cleaned["company"]:
        errors.append("Company name is required.")
    elif len(cleaned["company"]) > 80:
        errors.append("Company name must be 80 characters or fewer.")

    if not cleaned["role"]:
        errors.append("Role / position is required.")
    elif len(cleaned["role"]) > 100:
        errors.append("Role / position must be 100 characters or fewer.")

    if cleaned["difficulty"] not in DIFFICULTIES:
        errors.append("Please select a valid difficulty level (Easy, Medium, or Hard).")

    if cleaned["outcome"] not in OUTCOMES:
        errors.append("Please select a valid interview outcome.")

    try:
        rounds_val = int(cleaned["rounds"])
        if not 1 <= rounds_val <= 20:
            raise ValueError()
        cleaned["rounds"] = rounds_val
    except ValueError:
        errors.append("Number of rounds must be a whole number between 1 and 20.")

    try:
        rating_val = int(cleaned["rating"])
        if not 1 <= rating_val <= 5:
            raise ValueError()
        cleaned["rating"] = rating_val
    except ValueError:
        errors.append("Overall rating must be between 1 and 5.")

    if cleaned["interview_date"]:
        try:
            datetime.strptime(cleaned["interview_date"], "%Y-%m-%d")
        except ValueError:
            errors.append("Interview date must be a valid YYYY-MM-DD date.")

    if len(cleaned["location"]) > 80:
        errors.append("Location / mode must be 80 characters or fewer.")

    if not cleaned["summary"]:
        errors.append("Interview experience summary is required.")
    elif len(cleaned["summary"]) < 20:
        errors.append("Please write at least 20 characters in the experience summary.")
    elif len(cleaned["summary"]) > 4000:
        errors.append("Experience summary must be 4000 characters or fewer.")

    if len(cleaned["questions"]) > 3000:
        errors.append("Questions section must be 3000 characters or fewer.")

    if len(cleaned["tips"]) > 2000:
        errors.append("Tips section must be 2000 characters or fewer.")

    if not cleaned["author"]:
        cleaned["author"] = "Anonymous"
    elif len(cleaned["author"]) > 60:
        errors.append("Display name must be 60 characters or fewer.")

    return cleaned, errors


def _build_filter_query(args):
    clauses = []
    params = []

    q = (args.get("q") or "").strip()
    company = (args.get("company") or "").strip()
    role = (args.get("role") or "").strip()
    difficulty = (args.get("difficulty") or "").strip()
    outcome = (args.get("outcome") or "").strip()
    sort_key = (args.get("sort") or "newest").strip()

    if sort_key not in SORT_OPTIONS:
        sort_key = "newest"

    if q:
        like_term = f"%{q}%"
        clauses.append(
            "(company LIKE ? OR role LIKE ? OR summary LIKE ? OR questions LIKE ? OR tips LIKE ? OR location LIKE ?)"
        )
        params.extend([like_term] * 6)

    if company:
        clauses.append("LOWER(company) = LOWER(?)")
        params.append(company)

    if role:
        clauses.append("LOWER(role) = LOWER(?)")
        params.append(role)

    if difficulty in DIFFICULTIES:
        clauses.append("difficulty = ?")
        params.append(difficulty)
    else:
        difficulty = ""

    if outcome in OUTCOMES:
        clauses.append("outcome = ?")
        params.append(outcome)
    else:
        outcome = ""

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order_sql = SORT_OPTIONS[sort_key][1]

    filters = {
        "q": q,
        "company": company,
        "role": role,
        "difficulty": difficulty,
        "outcome": outcome,
        "sort": sort_key,
    }
    return where_sql, order_sql, params, filters


def _ensure_csrf_token() -> str:
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(16)
        session["csrf_token"] = token
    return token


def _verify_csrf() -> None:
    expected = session.get("csrf_token")
    submitted = request.form.get("csrf_token")
    if not expected or not submitted or not secrets.compare_digest(expected, submitted):
        abort(400, description="Invalid or missing CSRF token. Please reload the page and try again.")


def create_app(test_config=None) -> Flask:
    app = Flask(__name__)
    default_db = Path(app.root_path) / "data" / "interviews.db"

    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        DATABASE=str(default_db),
        SEED_DB=True,
    )

    if test_config is not None:
        app.config.update(test_config)

    init_db_app(app)

    with app.app_context():
        init_db(seed=app.config.get("SEED_DB", True))

    @app.after_request
    def set_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        return response

    @app.context_processor
    def inject_globals():
        return {
            "csrf_token": _ensure_csrf_token,
            "DIFFICULTIES": DIFFICULTIES,
            "OUTCOMES": OUTCOMES,
            "SORT_OPTIONS": SORT_OPTIONS,
            "current_year": datetime.now().year,
        }

    @app.template_filter("difficulty_badge")
    def difficulty_badge(level: str) -> str:
        return {
            "Easy": "text-bg-success-subtle text-success border border-success-subtle",
            "Medium": "text-bg-warning-subtle text-warning-emphasis border border-warning-subtle",
            "Hard": "text-bg-danger-subtle text-danger border border-danger-subtle",
        }.get(level, "text-bg-secondary")

    @app.template_filter("outcome_badge")
    def outcome_badge(status: str) -> str:
        return {
            "Selected": "text-bg-primary-subtle text-primary border border-primary-subtle",
            "Rejected": "text-bg-secondary-subtle text-secondary-emphasis border border-secondary-subtle",
            "Pending": "text-bg-info-subtle text-info-emphasis border border-info-subtle",
            "Withdrew": "text-bg-light text-muted border",
        }.get(status, "text-bg-light text-dark border")

    @app.template_filter("format_date")
    def format_date(value: str) -> str:
        if not value:
            return "Not specified"
        for fmt in ("%Y-%m-%d", "%Y-%m-%d %H:%M:%S"):
            try:
                return datetime.strptime(value, fmt).strftime("%b %d, %Y")
            except ValueError:
                continue
        return value

    @app.route("/")
    def index():
        db = get_db()
        where_sql, order_sql, params, filters = _build_filter_query(request.args)

        try:
            page = max(1, int(request.args.get("page", 1)))
        except ValueError:
            page = 1

        total_filtered = db.execute(
            f"SELECT COUNT(*) FROM experiences {where_sql}", params
        ).fetchone()[0]

        total_pages = max(1, math.ceil(total_filtered / PAGE_SIZE))
        if page > total_pages:
            page = total_pages
        offset = (page - 1) * PAGE_SIZE

        experiences = db.execute(
            f"""
            SELECT * FROM experiences
            {where_sql}
            ORDER BY {order_sql}
            LIMIT ? OFFSET ?
            """,
            params + [PAGE_SIZE, offset],
        ).fetchall()

        companies = [
            row["company"]
            for row in db.execute(
                "SELECT DISTINCT company FROM experiences ORDER BY company COLLATE NOCASE ASC"
            ).fetchall()
        ]
        roles = [
            row["role"]
            for row in db.execute(
                "SELECT DISTINCT role FROM experiences ORDER BY role COLLATE NOCASE ASC"
            ).fetchall()
        ]

        stats_row = db.execute(
            """
            SELECT
                COUNT(*) AS total,
                COUNT(DISTINCT LOWER(company)) AS company_count,
                COUNT(DISTINCT LOWER(role)) AS role_count,
                SUM(CASE WHEN difficulty = 'Easy' THEN 1 ELSE 0 END) AS easy_count,
                SUM(CASE WHEN difficulty = 'Medium' THEN 1 ELSE 0 END) AS medium_count,
                SUM(CASE WHEN difficulty = 'Hard' THEN 1 ELSE 0 END) AS hard_count
            FROM experiences
            """
        ).fetchone()

        has_active_filters = any(
            [
                filters["q"],
                filters["company"],
                filters["role"],
                filters["difficulty"],
                filters["outcome"],
            ]
        )

        return render_template(
            "index.html",
            experiences=experiences,
            companies=companies,
            roles=roles,
            filters=filters,
            has_active_filters=has_active_filters,
            stats=stats_row,
            total_filtered=total_filtered,
            page=page,
            total_pages=total_pages,
        )

    @app.route("/companies")
    def companies():
        db = get_db()
        company_rows = db.execute(
            """
            SELECT
                company,
                COUNT(*) AS total,
                COUNT(DISTINCT LOWER(role)) AS role_count,
                ROUND(AVG(rating), 1) AS avg_rating,
                SUM(CASE WHEN difficulty = 'Easy' THEN 1 ELSE 0 END) AS easy_count,
                SUM(CASE WHEN difficulty = 'Medium' THEN 1 ELSE 0 END) AS medium_count,
                SUM(CASE WHEN difficulty = 'Hard' THEN 1 ELSE 0 END) AS hard_count
            FROM experiences
            GROUP BY LOWER(company)
            ORDER BY total DESC, company COLLATE NOCASE ASC
            """
        ).fetchall()

        role_rows = db.execute(
            """
            SELECT
                role,
                COUNT(*) AS total,
                COUNT(DISTINCT LOWER(company)) AS company_count,
                SUM(CASE WHEN difficulty = 'Easy' THEN 1 ELSE 0 END) AS easy_count,
                SUM(CASE WHEN difficulty = 'Medium' THEN 1 ELSE 0 END) AS medium_count,
                SUM(CASE WHEN difficulty = 'Hard' THEN 1 ELSE 0 END) AS hard_count
            FROM experiences
            GROUP BY LOWER(role)
            ORDER BY total DESC, role COLLATE NOCASE ASC
            """
        ).fetchall()

        return render_template(
            "companies.html",
            company_rows=company_rows,
            role_rows=role_rows,
        )

    @app.route("/share", methods=["GET", "POST"])
    def share():
        db = get_db()
        existing_companies = [
            row["company"]
            for row in db.execute(
                "SELECT DISTINCT company FROM experiences ORDER BY company COLLATE NOCASE ASC"
            ).fetchall()
        ]
        existing_roles = [
            row["role"]
            for row in db.execute(
                "SELECT DISTINCT role FROM experiences ORDER BY role COLLATE NOCASE ASC"
            ).fetchall()
        ]

        if request.method == "POST":
            _verify_csrf()
            cleaned, errors = _validate_experience_form(request.form)
            if errors:
                for err in errors:
                    flash(err, "danger")
                return (
                    render_template(
                        "form.html",
                        mode="create",
                        form_data=cleaned,
                        existing_companies=existing_companies,
                        existing_roles=existing_roles,
                    ),
                    400,
                )

            cursor = db.execute(
                """
                INSERT INTO experiences (
                    company, role, difficulty, outcome, rounds, interview_date,
                    location, rating, summary, questions, tips, author
                ) VALUES (
                    :company, :role, :difficulty, :outcome, :rounds, :interview_date,
                    :location, :rating, :summary, :questions, :tips, :author
                )
                """,
                cleaned,
            )
            db.commit()
            flash("Interview experience shared successfully. Thank you for contributing!", "success")
            return redirect(url_for("detail", exp_id=cursor.lastrowid))

        default_data = {
            "company": request.args.get("company", ""),
            "role": request.args.get("role", ""),
            "difficulty": "Medium",
            "outcome": "Pending",
            "rounds": 3,
            "interview_date": "",
            "location": "",
            "rating": 4,
            "summary": "",
            "questions": "",
            "tips": "",
            "author": "",
        }
        return render_template(
            "form.html",
            mode="create",
            form_data=default_data,
            existing_companies=existing_companies,
            existing_roles=existing_roles,
        )

    @app.route("/experiences/<int:exp_id>")
    def detail(exp_id: int):
        db = get_db()
        exp = db.execute(
            "SELECT * FROM experiences WHERE id = ?", (exp_id,)
        ).fetchone()
        if exp is None:
            abort(404)

        related = db.execute(
            """
            SELECT id, company, role, difficulty, outcome, rating, interview_date, created_at
            FROM experiences
            WHERE id != ? AND (LOWER(company) = LOWER(?) OR LOWER(role) = LOWER(?))
            ORDER BY (LOWER(company) = LOWER(?)) DESC, created_at DESC
            LIMIT 3
            """,
            (exp_id, exp["company"], exp["role"], exp["company"]),
        ).fetchall()

        question_lines = [
            line.strip()
            for line in (exp["questions"] or "").splitlines()
            if line.strip()
        ]

        return render_template(
            "detail.html",
            exp=exp,
            question_lines=question_lines,
            related=related,
        )

    @app.route("/experiences/<int:exp_id>/edit", methods=["GET", "POST"])
    def edit(exp_id: int):
        db = get_db()
        exp = db.execute(
            "SELECT * FROM experiences WHERE id = ?", (exp_id,)
        ).fetchone()
        if exp is None:
            abort(404)

        existing_companies = [
            row["company"]
            for row in db.execute(
                "SELECT DISTINCT company FROM experiences ORDER BY company COLLATE NOCASE ASC"
            ).fetchall()
        ]
        existing_roles = [
            row["role"]
            for row in db.execute(
                "SELECT DISTINCT role FROM experiences ORDER BY role COLLATE NOCASE ASC"
            ).fetchall()
        ]

        if request.method == "POST":
            _verify_csrf()
            cleaned, errors = _validate_experience_form(request.form)
            if errors:
                for err in errors:
                    flash(err, "danger")
                return (
                    render_template(
                        "form.html",
                        mode="edit",
                        exp_id=exp_id,
                        form_data=cleaned,
                        existing_companies=existing_companies,
                        existing_roles=existing_roles,
                    ),
                    400,
                )

            cleaned["id"] = exp_id
            db.execute(
                """
                UPDATE experiences
                SET company = :company,
                    role = :role,
                    difficulty = :difficulty,
                    outcome = :outcome,
                    rounds = :rounds,
                    interview_date = :interview_date,
                    location = :location,
                    rating = :rating,
                    summary = :summary,
                    questions = :questions,
                    tips = :tips,
                    author = :author,
                    updated_at = datetime('now')
                WHERE id = :id
                """,
                cleaned,
            )
            db.commit()
            flash("Interview experience updated successfully.", "success")
            return redirect(url_for("detail", exp_id=exp_id))

        return render_template(
            "form.html",
            mode="edit",
            exp_id=exp_id,
            form_data=dict(exp),
            existing_companies=existing_companies,
            existing_roles=existing_roles,
        )

    @app.route("/experiences/<int:exp_id>/delete", methods=["POST"])
    def delete(exp_id: int):
        _verify_csrf()
        db = get_db()
        exp = db.execute(
            "SELECT id, company, role FROM experiences WHERE id = ?", (exp_id,)
        ).fetchone()
        if exp is None:
            abort(404)

        db.execute("DELETE FROM experiences WHERE id = ?", (exp_id,))
        db.commit()
        flash(f"Deleted experience for {exp['role']} at {exp['company']}.", "info")
        return redirect(url_for("index"))

    @app.route("/api/experiences")
    def api_experiences():
        db = get_db()
        where_sql, order_sql, params, filters = _build_filter_query(request.args)
        rows = db.execute(
            f"SELECT * FROM experiences {where_sql} ORDER BY {order_sql}",
            params,
        ).fetchall()
        return jsonify(
            {
                "count": len(rows),
                "filters": filters,
                "items": [dict(row) for row in rows],
            }
        )

    @app.errorhandler(404)
    def page_not_found(error):
        return render_template("404.html"), 404

    @app.errorhandler(500)
    def server_error(error):
        return render_template("500.html"), 500

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=5000)
