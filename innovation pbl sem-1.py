"""
Digital Complaint and Feedback Portal
NIET B.Tech CSE (AIML) - Innovation and Entrepreneurship PBL

Run:
    pip install -r requirements.txt
    python app.py

Demo accounts are created automatically on first run:
    Student: student@demo.com / Student@123
    Officer: officer@demo.com / Officer@123
    Admin:   admin@demo.com / Admin@123

Change all demo passwords before deploying publicly.
"""
import os
import re
import secrets
import sqlite3
from datetime import datetime
from functools import wraps
from pathlib import Path

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, abort, send_from_directory
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
DATABASE = BASE_DIR / "portal.db"
UPLOAD_FOLDER = BASE_DIR / "static" / "uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-this-secret")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB
app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)

UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)

CATEGORIES = [
    "Classroom", "Hostel", "Water Supply", "Electricity",
    "Wi-Fi / Internet", "Cleanliness", "Library", "Transport", "Other"
]
STATUSES = ["Submitted", "Assigned", "In Progress", "Resolved", "Rejected"]


def get_db():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    with get_db() as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('student','officer','admin')),
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tracking_id TEXT NOT NULL UNIQUE,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL,
                location TEXT NOT NULL,
                photo TEXT,
                status TEXT NOT NULL DEFAULT 'Submitted',
                assigned_to INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                rating INTEGER,
                feedback TEXT,
                FOREIGN KEY(user_id) REFERENCES users(id),
                FOREIGN KEY(assigned_to) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS status_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                note TEXT,
                changed_by INTEGER,
                created_at TEXT NOT NULL,
                FOREIGN KEY(complaint_id) REFERENCES complaints(id),
                FOREIGN KEY(changed_by) REFERENCES users(id)
            );
        """)
        demo_users = [
            ("Demo Student", "student@demo.com", "Student@123", "student"),
            ("Demo Officer", "officer@demo.com", "Officer@123", "officer"),
            ("Demo Admin", "admin@demo.com", "Admin@123", "admin"),
        ]
        for name, email, password, role in demo_users:
            exists = db.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
            if not exists:
                db.execute(
                    "INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                    (name, email, generate_password_hash(password), role, now())
                )


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def current_user():
    if "user_id" not in session:
        return None
    with get_db() as db:
        return db.execute("SELECT id,name,email,role FROM users WHERE id=?",
                          (session["user_id"],)).fetchone()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def roles_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user or user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.context_processor
def inject_globals():
    return {"logged_in_user": current_user(), "categories": CATEGORIES}


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or len(name) > 80 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            flash("Enter a valid name and email address.", "danger")
            return render_template("register.html")
        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
            return render_template("register.html")
        try:
            with get_db() as db:
                db.execute(
                    "INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                    (name, email, generate_password_hash(password), "student", now())
                )
            flash("Account created. You can now log in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("An account with this email already exists.", "danger")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with get_db() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    with get_db() as db:
        if user["role"] == "student":
            complaints = db.execute(
                "SELECT * FROM complaints WHERE user_id=? ORDER BY created_at DESC",
                (user["id"],)
            ).fetchall()
            return render_template("student_dashboard.html", complaints=complaints)
        if user["role"] == "officer":
            complaints = db.execute("""
                SELECT c.*, u.name AS student_name
                FROM complaints c JOIN users u ON u.id=c.user_id
                ORDER BY CASE c.status WHEN 'Submitted' THEN 0 ELSE 1 END, c.created_at DESC
            """).fetchall()
            return render_template("officer_dashboard.html", complaints=complaints)
        complaints = db.execute("""
            SELECT c.*, u.name AS student_name
            FROM complaints c JOIN users u ON u.id=c.user_id
            ORDER BY c.created_at DESC
        """).fetchall()
        total = len(complaints)
        counts = {status: db.execute(
            "SELECT COUNT(*) FROM complaints WHERE status=?", (status,)
        ).fetchone()[0] for status in STATUSES}
        category_counts = db.execute("""
            SELECT category, COUNT(*) AS total FROM complaints
            GROUP BY category ORDER BY total DESC
        """).fetchall()
    return render_template("admin_dashboard.html", complaints=complaints,
                           total=total, counts=counts, category_counts=category_counts)


@app.route("/complaints/new", methods=["GET", "POST"])
@roles_required("student")
def new_complaint():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "")
        location = request.form.get("location", "").strip()
        if not title or not description or not location or category not in CATEGORIES:
            flash("Please complete all required fields.", "danger")
            return render_template("new_complaint.html")
        if len(title) > 120 or len(description) > 3000 or len(location) > 160:
            flash("Please keep the title, description and location within the indicated limits.", "danger")
            return render_template("new_complaint.html")

        photo_name = None
        photo = request.files.get("photo")
        if photo and photo.filename:
            if not allowed_file(photo.filename):
                flash("Photo must be PNG, JPG, JPEG or WEBP.", "danger")
                return render_template("new_complaint.html")
            extension = secure_filename(photo.filename).rsplit(".", 1)[1].lower()
            photo_name = f"{secrets.token_hex(16)}.{extension}"
            photo.save(UPLOAD_FOLDER / photo_name)

        tracking_id = "DCP-" + secrets.token_hex(4).upper()
        timestamp = now()
        user = current_user()
        with get_db() as db:
            cursor = db.execute("""
                INSERT INTO complaints
                (tracking_id,user_id,title,description,category,location,photo,status,created_at,updated_at)
                VALUES(?,?,?,?,?,?,?,'Submitted',?,?)
            """, (tracking_id, user["id"], title, description, category,
                  location, photo_name, timestamp, timestamp))
            complaint_id = cursor.lastrowid
            db.execute("""
                INSERT INTO status_history(complaint_id,status,note,changed_by,created_at)
                VALUES(?,?,?,?,?)
            """, (complaint_id, "Submitted", "Complaint received.", user["id"], timestamp))
        flash(f"Complaint submitted. Your tracking ID is {tracking_id}.", "success")
        return redirect(url_for("complaint_detail", complaint_id=complaint_id))
    return render_template("new_complaint.html")


@app.route("/complaints/<int:complaint_id>")
@login_required
def complaint_detail(complaint_id):
    user = current_user()
    with get_db() as db:
        complaint = db.execute("""
            SELECT c.*, u.name AS student_name, a.name AS officer_name
            FROM complaints c
            JOIN users u ON u.id=c.user_id
            LEFT JOIN users a ON a.id=c.assigned_to
            WHERE c.id=?
        """, (complaint_id,)).fetchone()
        if not complaint:
            abort(404)
        if user["role"] == "student" and complaint["user_id"] != user["id"]:
            abort(403)
        history = db.execute("""
            SELECT h.*, u.name AS actor_name FROM status_history h
            LEFT JOIN users u ON u.id=h.changed_by
            WHERE h.complaint_id=? ORDER BY h.created_at ASC
        """, (complaint_id,)).fetchall()
    return render_template("complaint_detail.html", complaint=complaint, history=history)


@app.route("/track", methods=["GET", "POST"])
def track():
    complaint = None
    if request.method == "POST":
        tracking_id = request.form.get("tracking_id", "").strip().upper()
        email = request.form.get("email", "").strip().lower()
        with get_db() as db:
            complaint = db.execute("""
                SELECT c.* FROM complaints c JOIN users u ON u.id=c.user_id
                WHERE c.tracking_id=? AND u.email=?
            """, (tracking_id, email)).fetchone()
        if not complaint:
            flash("No matching complaint found. Check the tracking ID and registered email.", "warning")
    return render_template("track.html", complaint=complaint)


@app.route("/complaints/<int:complaint_id>/update", methods=["POST"])
@roles_required("officer", "admin")
def update_complaint(complaint_id):
    status = request.form.get("status", "")
    note = request.form.get("note", "").strip()
    assigned_to = request.form.get("assigned_to")
    if status not in STATUSES:
        abort(400)
    user = current_user()
    with get_db() as db:
        complaint = db.execute("SELECT * FROM complaints WHERE id=?", (complaint_id,)).fetchone()
        if not complaint:
            abort(404)
        assignee = complaint["assigned_to"]
        if assigned_to:
            officer = db.execute("SELECT id FROM users WHERE id=? AND role='officer'",
                                 (assigned_to,)).fetchone()
            if not officer:
                flash("Selected officer is not valid.", "danger")
                return redirect(url_for("complaint_detail", complaint_id=complaint_id))
            assignee = officer["id"]
        timestamp = now()
        db.execute("UPDATE complaints SET status=?, assigned_to=?, updated_at=? WHERE id=?",
                   (status, assignee, timestamp, complaint_id))
        db.execute("""
            INSERT INTO status_history(complaint_id,status,note,changed_by,created_at)
            VALUES(?,?,?,?,?)
        """, (complaint_id, status, note or f"Status changed to {status}.",
              user["id"], timestamp))
    flash("Complaint updated.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint_id))


@app.route("/complaints/<int:complaint_id>/feedback", methods=["POST"])
@roles_required("student")
def add_feedback(complaint_id):
    user = current_user()
    try:
        rating = int(request.form.get("rating", ""))
    except ValueError:
        rating = 0
    feedback = request.form.get("feedback", "").strip()
    if rating not in range(1, 6):
        flash("Please select a rating from 1 to 5.", "danger")
        return redirect(url_for("complaint_detail", complaint_id=complaint_id))
    with get_db() as db:
        complaint = db.execute("SELECT * FROM complaints WHERE id=? AND user_id=?",
                               (complaint_id, user["id"])).fetchone()
        if not complaint:
            abort(404)
        if complaint["status"] != "Resolved":
            flash("Feedback can be submitted after a complaint is resolved.", "warning")
        else:
            db.execute("UPDATE complaints SET rating=?, feedback=? WHERE id=?",
                       (rating, feedback[:1000], complaint_id))
            flash("Thank you for your feedback.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint_id))


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="The page or complaint could not be found."), 404


@app.errorhandler(413)
def too_large(_error):
    flash("Upload is too large. Maximum file size is 5 MB.", "danger")
    return redirect(request.referrer or url_for("dashboard"))


if __name__ == "__main__":
    init_db()
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
