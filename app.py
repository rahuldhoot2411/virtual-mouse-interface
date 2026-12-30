import atexit
import os
import re
import subprocess
import sys
from pathlib import Path
from threading import Lock

import bcrypt
from flask import Flask, flash, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFError, CSRFProtect
from mysql.connector import Error, IntegrityError

from db.connection import ConfigurationError, get_connection

ROOT = Path(__file__).resolve().parent
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY")
if not app.secret_key or len(app.secret_key.strip()) < 32:
    raise ConfigurationError(
        "Generate a random SECRET_KEY in .env before starting the dashboard. See README.md."
    )
app.config.update(
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_NAME="virtual_mouse_session",
    TRUSTED_HOSTS=["localhost", "127.0.0.1"],
    MAX_CONTENT_LENGTH=16384,
)
CSRFProtect(app)

# This dashboard runs in one local process and controls a single webcam.
mouse_lock = Lock()
mouse_process = None
mouse_owner = None


@atexit.register
def stop_mouse(owner=None):
    with mouse_lock:
        if owner is not None and owner != mouse_owner:
            return
        if mouse_process is None or mouse_process.poll() is not None:
            return
        try:
            mouse_process.terminate()
            try:
                mouse_process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                mouse_process.kill()
                mouse_process.wait(timeout=2)
        except (OSError, subprocess.TimeoutExpired):
            app.logger.warning("Could not confirm that the controller stopped.")
            return False
        return True


@app.after_request
def private_page(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Content-Security-Policy"] = (
        "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; "
        "base-uri 'none'; form-action 'self'"
    )
    return response


@app.errorhandler(CSRFError)
def stale_form(error):
    return "Invalid or expired form. Go back, refresh the page and try again.", 400


@app.errorhandler(ConfigurationError)
def configuration_error(error):
    return str(error), 503


@app.errorhandler(Error)
def database_error(error):
    app.logger.error("MySQL error %s", error.errno)
    return "Database unavailable. Check your local .env and run python -m checks.database.", 503


@app.route("/")
def home():
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip()
        password = request.form["password"].encode("utf-8")
        if (
            not username
            or len(username) > 64
            or len(email) > 254
            or not re.fullmatch(r"[^@\s]+@[^@\s]+", email)
        ):
            flash("Enter a username and a valid email address.", "danger")
        elif not 1 <= len(password) <= 72:
            flash("Use a password between 1 and 72 UTF-8 bytes.", "danger")
        else:
            hashed = bcrypt.hashpw(password, bcrypt.gensalt()).decode("ascii")
            try:
                with get_connection() as conn, conn.cursor() as cursor:
                    cursor.execute(
                        "INSERT INTO users (username, email, password_hash) VALUES (%s, %s, %s)",
                        (username, email, hashed),
                    )
                    conn.commit()
            except IntegrityError as error:
                if error.errno != 1062:
                    raise
                flash("Username or email already exists.", "danger")
            else:
                flash("Registration successful! Please log in.", "success")
                return redirect(url_for("login"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    # Switching accounts must go through logout so the old controller stops.
    if "user_id" in session:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"].encode("utf-8")
        with get_connection() as conn, conn.cursor(dictionary=True) as cursor:
            cursor.execute(
                "SELECT id, username, password_hash FROM users WHERE username = %s",
                (username,),
            )
            user = cursor.fetchone()
            valid = False
            if user and 0 < len(password) <= 72:
                try:
                    valid = bcrypt.checkpw(password, user["password_hash"].encode("utf-8"))
                except ValueError:
                    app.logger.warning("Invalid stored password hash.")
            if valid:
                cursor.execute("UPDATE users SET last_login = NOW() WHERE id = %s", (user["id"],))
                conn.commit()
                session.clear()
                session.update(user_id=user["id"], username=user["username"])
                return redirect(url_for("dashboard"))
        flash("Invalid username or password.", "danger")
    return render_template("login.html")


def recent_actions(limit):
    with get_connection() as conn, conn.cursor(dictionary=True) as cursor:
        cursor.execute(
            "SELECT action_type, logged_at FROM activity_logs "
            "WHERE user_id = %s ORDER BY logged_at DESC, id DESC LIMIT %s",
            (session["user_id"], limit),
        )
        return cursor.fetchall()


@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        flash("Please log in first.", "warning")
        return redirect(url_for("login"))
    return render_template("dashboard.html", username=session["username"], logs=recent_actions(5))


@app.post("/launch")
def launch():
    global mouse_process, mouse_owner
    if "user_id" not in session:
        return redirect(url_for("login"))
    with mouse_lock:
        if mouse_process is not None and mouse_process.poll() is None:
            flash(
                "Virtual Mouse is already running. Press Q in the camera window to stop.", "warning"
            )
        else:
            try:
                mouse_process = subprocess.Popen(
                    [sys.executable, str(ROOT / "mouse_process.py"), str(session["user_id"])],
                    cwd=ROOT,
                )
            except OSError:
                flash("Could not start Virtual Mouse. Check your Python environment.", "danger")
            else:
                mouse_owner = session["user_id"]
                flash("Starting Virtual Mouse. If no window opens, check the terminal.", "success")
    return redirect(url_for("dashboard"))


@app.route("/logs")
def logs():
    if "user_id" not in session:
        return redirect(url_for("login"))
    return render_template("logs.html", username=session["username"], logs=recent_actions(50))


@app.post("/logout")
def logout():
    failed = "user_id" in session and stop_mouse(session["user_id"]) is False
    session.clear()
    if failed:
        flash("Logged out. Press Q in the camera window if it is still open.", "warning")
    else:
        flash("Logged out successfully.", "success")
    return redirect(url_for("login"))
