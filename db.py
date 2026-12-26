from pathlib import Path
import sqlite3
from flask import current_app, g

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS experiences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company TEXT NOT NULL,
    role TEXT NOT NULL,
    difficulty TEXT NOT NULL CHECK (difficulty IN ('Easy', 'Medium', 'Hard')),
    outcome TEXT NOT NULL DEFAULT 'Pending' CHECK (outcome IN ('Selected', 'Rejected', 'Pending', 'Withdrew')),
    rounds INTEGER NOT NULL DEFAULT 1 CHECK (rounds >= 1 AND rounds <= 20),
    interview_date TEXT,
    location TEXT,
    rating INTEGER NOT NULL DEFAULT 3 CHECK (rating >= 1 AND rating <= 5),
    summary TEXT NOT NULL,
    questions TEXT,
    tips TEXT,
    author TEXT NOT NULL DEFAULT 'Anonymous',
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_experiences_company ON experiences (company);
CREATE INDEX IF NOT EXISTS idx_experiences_role ON experiences (role);
CREATE INDEX IF NOT EXISTS idx_experiences_difficulty ON experiences (difficulty);
CREATE INDEX IF NOT EXISTS idx_experiences_created_at ON experiences (created_at DESC);
"""

SAMPLE_EXPERIENCES = [
    {
        "company": "Google",
        "role": "Software Engineer",
        "difficulty": "Hard",
        "outcome": "Selected",
        "rounds": 5,
        "interview_date": "2026-10-14",
        "location": "Bengaluru (Hybrid)",
        "rating": 5,
        "author": "Ananya R.",
        "summary": (
            "Started with a 45-minute phone screen focusing on graph traversal. "
            "The onsite loop had three coding rounds covering dynamic programming, "
            "tries, and interval scheduling, followed by a Googleyness & leadership "
            "round. Interviewers were collaborative and cared deeply about edge cases "
            "and time-space trade-offs."
        ),
        "questions": (
            "1. Design an autocomplete prefix matcher supporting top-k ranking.\n"
            "2. Find the shortest path in a weighted grid with one obstacle removal.\n"
            "3. Merge overlapping meeting schedules and find free slots for N people.\n"
            "4. Tell me about a time you disagreed with a technical decision."
        ),
        "tips": (
            "Think out loud before jumping into code. Dry-run your solution with a "
            "small example and explicitly discuss complexity."
        ),
    },
    {
        "company": "Microsoft",
        "role": "Software Engineer",
        "difficulty": "Medium",
        "outcome": "Selected",
        "rounds": 4,
        "interview_date": "2026-09-22",
        "location": "Hyderabad",
        "rating": 5,
        "author": "Rohan K.",
        "summary": (
            "Online assessment had two medium array/string problems. Virtual interviews "
            "consisted of two DSA rounds, one low-level design round, and a hiring "
            "manager conversation covering past projects and system debugging scenarios."
        ),
        "questions": (
            "1. Implement an LRU cache with O(1) get and put operations.\n"
            "2. Design a parking lot class hierarchy supporting multiple vehicle sizes.\n"
            "3. Check if a binary tree is height-balanced and find its lowest common ancestor.\n"
            "4. How do you diagnose a sudden latency spike in a REST API?"
        ),
        "tips": (
            "Write clean, modular code with meaningful variable names. Expect follow-up "
            "questions about concurrency and testability in the design round."
        ),
    },
    {
        "company": "Amazon",
        "role": "Backend Engineer",
        "difficulty": "Medium",
        "outcome": "Rejected",
        "rounds": 4,
        "interview_date": "2026-11-03",
        "location": "Remote",
        "rating": 3,
        "author": "Anonymous",
        "summary": (
            "Every round split time evenly between Leadership Principles (STAR format) "
            "and technical questions. The coding rounds were fair, but the system design "
            "round dug deeply into queue durability, retries, and idempotency."
        ),
        "questions": (
            "1. Top K frequent elements in a streaming dataset.\n"
            "2. Design a distributed notification service with retry logic.\n"
            "3. Describe a time you delivered under a tight deadline with incomplete info.\n"
            "4. How would you prevent duplicate payment processing?"
        ),
        "tips": (
            "Prepare 6-8 concrete stories mapped to Amazon Leadership Principles with "
            "measurable impact. Brush up on dead-letter queues and idempotency keys."
        ),
    },
    {
        "company": "Zoho",
        "role": "Software Developer",
        "difficulty": "Medium",
        "outcome": "Selected",
        "rounds": 5,
        "interview_date": "2026-08-18",
        "location": "Chennai (On-site)",
        "rating": 4,
        "author": "Karthik M.",
        "summary": (
            "Round 1 tested C/Java output prediction and aptitude. Round 2 was live "
            "problem solving without STL shortcuts. Round 3 was a 3-hour machine coding "
            "round building a console-based railway reservation app, followed by technical "
            "and HR discussions."
        ),
        "questions": (
            "1. Build a mini railway ticket booking system with RAC and waiting list logic.\n"
            "2. Rotate a matrix 90 degrees in place without extra space.\n"
            "3. Pattern printing and string parsing without regex.\n"
            "4. Explain normalization and indexing in relational databases."
        ),
        "tips": (
            "Practice structuring console apps cleanly into models and services under time "
            "pressure. Avoid relying heavily on built-in library shortcuts."
        ),
    },
    {
        "company": "TCS",
        "role": "System Engineer",
        "difficulty": "Easy",
        "outcome": "Selected",
        "rounds": 2,
        "interview_date": "2026-07-10",
        "location": "Chennai (Campus)",
        "rating": 4,
        "author": "Priya S.",
        "summary": (
            "Cleared the NQT written exam (aptitude plus two basic coding questions). "
            "The combined TR/MR/HR interview lasted around 25 minutes and focused heavily "
            "on my final-year project, SQL basics, and OOP principles."
        ),
        "questions": (
            "1. Difference between abstraction and encapsulation with real-world examples.\n"
            "2. Write an SQL query to find the second highest salary.\n"
            "3. Explain your academic project architecture and your exact contribution.\n"
            "4. Are you comfortable relocating and working across different tech stacks?"
        ),
        "tips": (
            "Know every line of your resume and project report thoroughly. Revise core "
            "DBMS, OOP, and basic SQL queries."
        ),
    },
    {
        "company": "Infosys",
        "role": "Data Analyst",
        "difficulty": "Easy",
        "outcome": "Selected",
        "rounds": 2,
        "interview_date": "2026-08-29",
        "location": "Remote",
        "rating": 4,
        "author": "Sneha V.",
        "summary": (
            "Straightforward and friendly process. First round assessed SQL joins, "
            "basic Python/Pandas manipulations, and Excel pivot tables. The HR round "
            "checked communication skills and availability."
        ),
        "questions": (
            "1. Explain INNER JOIN vs LEFT JOIN with sample table outputs.\n"
            "2. How do you handle missing values and outliers in a dataset?\n"
            "3. Write a Pandas snippet to group sales by region and sort descending.\n"
            "4. Explain a dashboard you built and who used it."
        ),
        "tips": (
            "Focus on explaining how data insights influence business decisions rather "
            "than just reciting formulas."
        ),
    },
    {
        "company": "Flipkart",
        "role": "Frontend Developer",
        "difficulty": "Medium",
        "outcome": "Pending",
        "rounds": 4,
        "interview_date": "2026-11-28",
        "location": "Bengaluru (Virtual)",
        "rating": 4,
        "author": "Vikram D.",
        "summary": (
            "Round 1 was a machine coding session to build a searchable product filter "
            "table in 90 minutes. Next rounds covered JavaScript fundamentals, browser "
            "rendering performance, and UI architecture for high-traffic sale events."
        ),
        "questions": (
            "1. Implement debounce and throttle from scratch in JavaScript.\n"
            "2. Build a paginated filterable product listing with debounced search.\n"
            "3. Explain the event loop, microtasks vs macrotasks, and closures.\n"
            "4. How do you optimize Core Web Vitals on an image-heavy storefront?"
        ),
        "tips": (
            "Keep your machine coding UI responsive and accessible. Mention loading "
            "skeletons, caching, and error states even if you do not finish every polish item."
        ),
    },
    {
        "company": "Atlassian",
        "role": "Backend Engineer",
        "difficulty": "Hard",
        "outcome": "Selected",
        "rounds": 5,
        "interview_date": "2026-10-02",
        "location": "Remote",
        "rating": 5,
        "author": "Meera N.",
        "summary": (
            "One of the most structured interviews I have done. Instead of trick LeetCode "
            "puzzles, the coding rounds felt like real engineering tasks focusing on "
            "clean interfaces, rate limiting, and unit testing. Values round was warm "
            "and conversational."
        ),
        "questions": (
            "1. Implement a sliding-window API rate limiter supporting per-user quotas.\n"
            "2. Design a collaborative document comment and notification system.\n"
            "3. Compute a ranked voting winner handling ties deterministically.\n"
            "4. Share a mistake you made in production and how your team responded."
        ),
        "tips": (
            "Write unit tests during the coding interview without being prompted and "
            "keep code easy to extend when the interviewer adds requirements."
        ),
    },
    {
        "company": "Accenture",
        "role": "Full Stack Developer",
        "difficulty": "Easy",
        "outcome": "Selected",
        "rounds": 3,
        "interview_date": "2026-06-15",
        "location": "Pune (Virtual)",
        "rating": 4,
        "author": "Arjun P.",
        "summary": (
            "Included a cognitive & technical assessment, a short coding test, and a "
            "behavioral-plus-technical interview. Questions stayed practical and focused "
            "on web fundamentals, Git workflows, and teamwork."
        ),
        "questions": (
            "1. Explain the difference between GET, POST, PUT, and PATCH.\n"
            "2. What is CORS and how do you resolve it in a web app?\n"
            "3. How do you resolve a Git merge conflict on a team branch?\n"
            "4. Describe a project challenge where you helped a teammate unblock their work."
        ),
        "tips": (
            "Keep answers concise and confident. Have a clear 60-second summary ready "
            "for each project listed on your resume."
        ),
    },
    {
        "company": "Uber",
        "role": "Software Engineer Intern",
        "difficulty": "Hard",
        "outcome": "Rejected",
        "rounds": 3,
        "interview_date": "2026-11-11",
        "location": "Bengaluru (Virtual)",
        "rating": 3,
        "author": "Anonymous",
        "summary": (
            "High bar on algorithmic speed and correctness. The CodeSignal OA required "
            "solving four problems in 70 minutes. Live rounds focused heavily on graphs "
            "and shortest-path optimizations with tight follow-up constraints."
        ),
        "questions": (
            "1. Minimum number of bus transfers to travel between two stops (BFS).\n"
            "2. Design a simplified driver-rider matching state machine.\n"
            "3. Find all pairs of coordinates within Manhattan distance K efficiently."
        ),
        "tips": (
            "Practice BFS/DFS and priority-queue problems under a strict timer so you "
            "can write bug-free implementations quickly."
        ),
    },
    {
        "company": "Swiggy",
        "role": "DevOps Engineer",
        "difficulty": "Medium",
        "outcome": "Withdrew",
        "rounds": 3,
        "interview_date": "2026-09-09",
        "location": "Bengaluru (Hybrid)",
        "rating": 4,
        "author": "Siddharth G.",
        "summary": (
            "Practical infrastructure rounds focusing on Linux troubleshooting, Docker "
            "networking, Kubernetes pod crashes, and CI/CD rollback strategies. Withdrew "
            "after accepting another offer."
        ),
        "questions": (
            "1. A Kubernetes pod is stuck in CrashLoopBackOff—walk through debugging it.\n"
            "2. Explain blue-green vs canary deployments and automated rollbacks.\n"
            "3. How would you reduce Docker image build size for a Python service?\n"
            "4. Write a shell command to find the top 10 IP addresses in an access log."
        ),
        "tips": (
            "Brush up on real Linux debugging commands (ss, lsof, journalctl, top) and "
            "be ready to discuss monitoring alerts and SLOs."
        ),
    },
    {
        "company": "Adobe",
        "role": "Data Scientist",
        "difficulty": "Hard",
        "outcome": "Pending",
        "rounds": 4,
        "interview_date": "2026-12-05",
        "location": "Noida (Hybrid)",
        "rating": 5,
        "author": "Divya T.",
        "summary": (
            "Balanced mix of probability, ML fundamentals, and applied product metrics. "
            "The case study round explored how to detect churn early and design an A/B "
            "experiment without leaking users across treatment and control."
        ),
        "questions": (
            "1. Derive the bias-variance trade-off and explain how regularization helps.\n"
            "2. How would you design an A/B test for a new subscription pricing banner?\n"
            "3. Given imbalanced classes (1% positive), which metrics and thresholds do you choose?\n"
            "4. Solve a conditional probability puzzle involving repeated coin tosses."
        ),
        "tips": (
            "Connect statistical choices to product cost (false positives vs false negatives). "
            "Revise hypothesis testing, p-values, and sample size estimation."
        ),
    },
]


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        db_path = Path(current_app.config["DATABASE"])
        db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(exception=None) -> None:
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db(seed: bool = True) -> None:
    db = get_db()
    db.executescript(SCHEMA_SQL)
    if seed:
        count = db.execute("SELECT COUNT(*) FROM experiences").fetchone()[0]
        if count == 0:
            seed_sample_data(db)
    db.commit()


def seed_sample_data(db: sqlite3.Connection) -> None:
    db.executemany(
        """
        INSERT INTO experiences (
            company, role, difficulty, outcome, rounds, interview_date,
            location, rating, summary, questions, tips, author
        ) VALUES (
            :company, :role, :difficulty, :outcome, :rounds, :interview_date,
            :location, :rating, :summary, :questions, :tips, :author
        )
        """,
        SAMPLE_EXPERIENCES,
    )


def init_app(app) -> None:
    app.teardown_appcontext(close_db)
