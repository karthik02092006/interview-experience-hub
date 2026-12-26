# InterviewHub

A simple, clean web application for sharing and browsing interview experiences categorized by **company**, **role**, and **difficulty level**.

Built with **Flask**, **SQLite**, and **Bootstrap 5**.

## Features

- **Browse & Filter (`/`)** — Filter experiences by keyword, company, role, difficulty (`Easy`, `Medium`, `Hard`), and outcome (`Selected`, `Rejected`, `Pending`, `Withdrew`), plus sorting and pagination.
- **Share Experience (`/share`)** — Submit interview details with autocomplete suggestions for existing companies and roles, process summary, questions asked, preparation tips, and optional anonymous posting.
- **Detailed View (`/experiences/<id>`)** — Read the full process, formatted question list, tips, quick category links, and related experiences.
- **Edit & Delete** — Full CRUD support with server-side validation, CSRF protection, and a Bootstrap confirmation modal for deletion.
- **Companies & Roles Overview (`/companies`)** — Grouped view showing experience counts, average ratings, and difficulty distribution bars.
- **Read-Only JSON API (`/api/experiences`)** — Query filtered experiences in JSON format.
- **Automatic SQLite Setup** — Creates `data/interviews.db` and seeds 12 sample experiences on first launch.

## Project Structure

```text
interview-experience-hub/
├── app.py              # Flask app factory, routes, validation, CSRF
├── db.py               # SQLite schema, connection helpers, sample data
├── requirements.txt    # Python dependencies (Flask only)
├── static/
│   ├── css/style.css   # Custom styling on top of Bootstrap 5
│   └── js/main.js      # Progressive enhancement (validation, counter, sort)
├── templates/
│   ├── base.html       # Shared layout, navbar, alerts, footer
│   ├── index.html      # Browse, stats, filters, card grid, pagination
│   ├── detail.html     # Single experience view + delete modal + related items
│   ├── form.html       # Create & edit form
│   ├── companies.html  # Companies & roles overview with difficulty bars
│   ├── 404.html        # Not found page
│   └── 500.html        # Server error page
└── tests/
    └── test_app.py     # Unit & integration tests (unittest)
```

## Getting Started

1. Open a terminal in `interview-experience-hub`:
   ```bash
   cd interview-experience-hub
   ```

2. (Optional) Create and activate a virtual environment:
   ```bash
   python -m venv .venv
   # Windows PowerShell
   .venv\Scripts\Activate.ps1
   # macOS / Linux
   source .venv/bin/activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Run the application:
   ```bash
   python app.py
   ```

5. Open `http://127.0.0.1:5000` in your browser.

## Running Tests

```bash
python -m unittest discover -s tests -v
```
