"""
app.py - Main entry point for the CampusConnect Flask web application.

Includes:
- Step 1: Flask setup + automatic SQLite database initialization.
- Step 2: Home page layout and white/blue/light-purple UI theme.
- Step 3: Student registration, login, and logout using Flask sessions.
- Step 4: Lost & Found item reporting with optional photo uploads.
- Step 5: Home page item feed, keyword search, and type/category/status filtering.
- Step 6: Item detail view, claim request submission, and student activity tracking.
- Step 7: Admin dashboard with stats, claim approval/rejection, and item moderation.
"""

from datetime import date
from functools import wraps
import os
import secrets
import sqlite3
from flask import Flask, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from database import get_db_connection, init_db

# Create the Flask application instance.
app = Flask(__name__)

# Use an environment variable for the session secret key, or generate a random
# key for local development so no secret is hardcoded in source code.
app.config["SECRET_KEY"] = os.environ.get(
    "FLASK_SECRET_KEY", secrets.token_hex(32)
)

# Configure uploaded item photo storage (inside static/uploads).
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB upload limit

ITEM_CATEGORIES = [
    "Electronics",
    "ID Card & Wallet",
    "Books & Notes",
    "Keys",
    "Bags & Clothing",
    "Accessories",
    "Other",
]

# Automatically create the SQLite tables and default admin when the app starts.
init_db()


def login_required(view):
    """Redirect unauthenticated users to the login page before running protected routes."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in first to continue.", "info")
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped_view


def admin_required(view):
    """Restrict access to users signed in with the 'admin' role."""
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in as an admin to access that page.", "info")
            return redirect(url_for("login"))
        if session.get("user_role") != "admin":
            flash("Access denied: Admin privileges are required.", "error")
            return redirect(url_for("home"))
        return view(*args, **kwargs)

    return wrapped_view


def allowed_file(filename):
    """Return True if the uploaded file has an allowed image extension."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_uploaded_image(file_storage):
    """
    Validate and save an uploaded item photo in static/uploads/.

    Returns the relative path inside `static/` (e.g. 'uploads/abc123_bottle.jpg')
    if a file was uploaded, or None if no file was chosen.
    Raises ValueError if the file type is unsupported.
    """
    if not file_storage or not file_storage.filename:
        return None

    if not allowed_file(file_storage.filename):
        raise ValueError(
            "Invalid image format. Please upload PNG, JPG, JPEG, GIF, or WEBP."
        )

    safe_name = secure_filename(file_storage.filename)
    unique_name = f"{secrets.token_hex(6)}_{safe_name}"
    save_path = os.path.join(UPLOAD_FOLDER, unique_name)
    file_storage.save(save_path)

    # Use forward slashes so url_for('static', filename=...) works on all OSes.
    return f"uploads/{unique_name}"


@app.errorhandler(413)
def file_too_large(_error):
    """Show a friendly error when an uploaded image exceeds 5 MB."""
    flash("Uploaded photo is too large. Maximum allowed size is 5 MB.", "error")
    return redirect(url_for("report_item"))


@app.route("/")
def home():
    """Render the CampusConnect home page with search and filter support."""
    search_query = request.args.get("q", "").strip()
    item_type = request.args.get("type", "all").strip().lower()
    category = request.args.get("category", "all").strip()
    status = request.args.get("status", "all").strip().lower()

    if item_type not in ("all", "lost", "found"):
        item_type = "all"
    if category != "all" and category not in ITEM_CATEGORIES:
        category = "all"
    if status not in ("all", "open", "claimed", "resolved"):
        status = "all"

    # Build a safe parameterized query using the active search/filter values.
    sql = """
        SELECT items.*, users.full_name AS reporter_name
        FROM items
        JOIN users ON items.user_id = users.id
        WHERE 1 = 1
    """
    params = []

    if search_query:
        like_pattern = f"%{search_query}%"
        sql += (
            " AND (items.title LIKE ? OR items.description LIKE ? "
            "OR items.location LIKE ?)"
        )
        params.extend([like_pattern, like_pattern, like_pattern])

    if item_type in ("lost", "found"):
        sql += " AND items.item_type = ?"
        params.append(item_type)

    if category != "all":
        sql += " AND items.category = ?"
        params.append(category)

    if status in ("open", "claimed", "resolved"):
        sql += " AND items.status = ?"
        params.append(status)

    sql += " ORDER BY items.created_at DESC, items.id DESC;"

    conn = get_db_connection()
    try:
        items = conn.execute(sql, params).fetchall()
        counts_row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_count,
                COALESCE(SUM(CASE WHEN item_type = 'lost' THEN 1 ELSE 0 END), 0) AS lost_count,
                COALESCE(SUM(CASE WHEN item_type = 'found' THEN 1 ELSE 0 END), 0) AS found_count
            FROM items;
            """
        ).fetchone()
    finally:
        conn.close()

    filters = {
        "q": search_query,
        "type": item_type,
        "category": category,
        "status": status,
    }
    has_active_filters = bool(
        search_query
        or item_type != "all"
        or category != "all"
        or status != "all"
    )

    return render_template(
        "index.html",
        items=items,
        categories=ITEM_CATEGORIES,
        filters=filters,
        has_active_filters=has_active_filters,
        stats=counts_row,
    )


@app.route("/item/<int:item_id>")
def item_detail(item_id):
    """Show full details for one item and its claim request form/status."""
    conn = get_db_connection()
    try:
        item = conn.execute(
            """
            SELECT
                items.*,
                users.full_name AS reporter_name,
                users.student_id AS reporter_student_id
            FROM items
            JOIN users ON items.user_id = users.id
            WHERE items.id = ?;
            """,
            (item_id,),
        ).fetchone()

        if item is None:
            flash("The requested item was not found.", "error")
            return redirect(url_for("home"))

        claim_count_row = conn.execute(
            "SELECT COUNT(*) AS count FROM claims WHERE item_id = ?;",
            (item_id,),
        ).fetchone()
        claim_count = claim_count_row["count"] if claim_count_row else 0

        user_claim = None
        if session.get("user_id"):
            user_claim = conn.execute(
                """
                SELECT * FROM claims
                WHERE item_id = ? AND claimant_id = ?
                ORDER BY id DESC
                LIMIT 1;
                """,
                (item_id, session["user_id"]),
            ).fetchone()
    finally:
        conn.close()

    return render_template(
        "item_detail.html",
        item=item,
        claim_count=claim_count,
        user_claim=user_claim,
    )


@app.route("/item/<int:item_id>/claim", methods=["POST"])
@login_required
def submit_claim(item_id):
    """Allow a logged-in student to submit a claim request for an open item."""
    proof_details = request.form.get("proof_details", "").strip()
    contact_phone = request.form.get("contact_phone", "").strip()

    if not proof_details or not contact_phone:
        flash("Please provide both verification details and a contact phone number.", "error")
        return redirect(url_for("item_detail", item_id=item_id))

    conn = get_db_connection()
    try:
        item = conn.execute(
            "SELECT * FROM items WHERE id = ?;", (item_id,)
        ).fetchone()

        if item is None:
            flash("The requested item was not found.", "error")
            return redirect(url_for("home"))

        if item["status"] != "open":
            flash("This item is no longer open for claims.", "error")
            return redirect(url_for("item_detail", item_id=item_id))

        if item["user_id"] == session["user_id"]:
            flash("You cannot submit a claim for your own item report.", "error")
            return redirect(url_for("item_detail", item_id=item_id))

        existing_claim = conn.execute(
            """
            SELECT id FROM claims
            WHERE item_id = ? AND claimant_id = ? AND status IN ('pending', 'approved')
            LIMIT 1;
            """,
            (item_id, session["user_id"]),
        ).fetchone()

        if existing_claim is not None:
            flash("You already have an active claim request for this item.", "info")
            return redirect(url_for("item_detail", item_id=item_id))

        conn.execute(
            """
            INSERT INTO claims (item_id, claimant_id, proof_details, contact_phone, status)
            VALUES (?, ?, ?, ?, 'pending');
            """,
            (item_id, session["user_id"], proof_details, contact_phone),
        )
        conn.commit()
    finally:
        conn.close()

    flash(
        "Claim request submitted! A campus admin will review your verification details.",
        "success",
    )
    return redirect(url_for("item_detail", item_id=item_id))


@app.route("/my-activity")
@login_required
def my_activity():
    """Show the logged-in user's reported items and submitted claim requests."""
    user_id = session["user_id"]
    conn = get_db_connection()
    try:
        my_items = conn.execute(
            """
            SELECT
                items.*,
                COUNT(claims.id) AS claim_count
            FROM items
            LEFT JOIN claims ON items.id = claims.item_id
            WHERE items.user_id = ?
            GROUP BY items.id
            ORDER BY items.created_at DESC, items.id DESC;
            """,
            (user_id,),
        ).fetchall()

        my_claims = conn.execute(
            """
            SELECT
                claims.*,
                items.title AS item_title,
                items.item_type AS item_type,
                items.location AS item_location,
                items.status AS item_status
            FROM claims
            JOIN items ON claims.item_id = items.id
            WHERE claims.claimant_id = ?
            ORDER BY claims.created_at DESC, claims.id DESC;
            """,
            (user_id,),
        ).fetchall()
    finally:
        conn.close()

    return render_template(
        "my_activity.html",
        my_items=my_items,
        my_claims=my_claims,
    )


@app.route("/report", methods=["GET", "POST"])
@login_required
def report_item():
    """Allow logged-in users to post a lost or found item report with an optional photo."""
    selected_type = request.args.get("type", "lost").lower()
    if selected_type not in ("lost", "found"):
        selected_type = "lost"

    today_date = date.today().isoformat()

    if request.method == "POST":
        item_type = request.form.get("item_type", "lost").strip().lower()
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        event_date = request.form.get("event_date", "").strip()
        location = request.form.get("location", "").strip()
        description = request.form.get("description", "").strip()
        image_file = request.files.get("image")

        form_data = {
            "title": title,
            "category": category,
            "event_date": event_date,
            "location": location,
            "description": description,
        }
        selected_type = item_type if item_type in ("lost", "found") else "lost"

        if (
            item_type not in ("lost", "found")
            or not title
            or category not in ITEM_CATEGORIES
            or not event_date
            or not location
            or not description
        ):
            flash("Please complete all required item fields.", "error")
            return render_template(
                "report_item.html",
                categories=ITEM_CATEGORIES,
                selected_type=selected_type,
                today_date=today_date,
                form_data=form_data,
            )

        try:
            image_path = save_uploaded_image(image_file)
        except ValueError as exc:
            flash(str(exc), "error")
            return render_template(
                "report_item.html",
                categories=ITEM_CATEGORIES,
                selected_type=selected_type,
                today_date=today_date,
                form_data=form_data,
            )

        conn = get_db_connection()
        try:
            conn.execute(
                """
                INSERT INTO items (
                    user_id, item_type, title, category, description,
                    location, event_date, image_path, status
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open');
                """,
                (
                    session["user_id"],
                    item_type,
                    title,
                    category,
                    description,
                    location,
                    event_date,
                    image_path,
                ),
            )
            conn.commit()
        finally:
            conn.close()

        flash(
            f"Your {item_type} item report ('{title}') has been posted!",
            "success",
        )
        return redirect(url_for("home"))

    return render_template(
        "report_item.html",
        categories=ITEM_CATEGORIES,
        selected_type=selected_type,
        today_date=today_date,
        form_data={},
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    """Register a new student account in SQLite."""
    # If already signed in, send the user back to the home page.
    if session.get("user_id"):
        return redirect(url_for("home"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        student_id = request.form.get("student_id", "").strip().upper()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        form_data = {
            "full_name": full_name,
            "student_id": student_id,
            "email": email,
        }

        # Validate all required fields before saving to the database.
        if not full_name or not student_id or not email or not password:
            flash("Please fill in all required fields.", "error")
            return render_template("register.html", form_data=form_data)

        if "@" not in email or "." not in email.split("@")[-1]:
            flash("Please enter a valid college email address.", "error")
            return render_template("register.html", form_data=form_data)

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("register.html", form_data=form_data)

        if password != confirm_password:
            flash("Passwords do not match. Please try again.", "error")
            return render_template("register.html", form_data=form_data)

        # Hash the password securely before storing it in SQLite.
        password_hash = generate_password_hash(password)

        conn = get_db_connection()
        try:
            conn.execute(
                """
                INSERT INTO users (full_name, student_id, email, password_hash, role)
                VALUES (?, ?, ?, ?, 'student');
                """,
                (full_name, student_id, email, password_hash),
            )
            conn.commit()
        except sqlite3.IntegrityError:
            flash(
                "An account with this Email or Student ID already exists.",
                "error",
            )
            return render_template("register.html", form_data=form_data)
        finally:
            conn.close()

        flash("Account created successfully! Please sign in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html", form_data={})


@app.route("/login", methods=["GET", "POST"])
def login():
    """Authenticate a student or admin and start a Flask session."""
    if session.get("user_id"):
        return redirect(url_for("home"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please enter both your email and password.", "error")
            return render_template("login.html", email=email)

        conn = get_db_connection()
        try:
            user = conn.execute(
                "SELECT * FROM users WHERE email = ?;", (email,)
            ).fetchone()
        finally:
            conn.close()

        # Check that the user exists and the hashed password matches.
        if user is None or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("login.html", email=email)

        # Store safe user info in the session cookie.
        session.clear()
        session["user_id"] = user["id"]
        session["user_name"] = user["full_name"]
        session["user_role"] = user["role"]
        session["student_id"] = user["student_id"]

        flash(f"Welcome back, {user['full_name']}!", "success")
        if user["role"] == "admin":
            return redirect(url_for("admin_dashboard"))
        return redirect(url_for("home"))

    return render_template("login.html", email="")


@app.route("/admin")
@admin_required
def admin_dashboard():
    """Render the Admin Dashboard with summary metrics, claims queue, and items table."""
    conn = get_db_connection()
    try:
        item_stats = conn.execute(
            """
            SELECT
                COUNT(*) AS total_items,
                COALESCE(SUM(CASE WHEN item_type = 'lost' THEN 1 ELSE 0 END), 0) AS lost_count,
                COALESCE(SUM(CASE WHEN item_type = 'found' THEN 1 ELSE 0 END), 0) AS found_count,
                COALESCE(SUM(CASE WHEN status = 'open' THEN 1 ELSE 0 END), 0) AS open_items,
                COALESCE(SUM(CASE WHEN status = 'claimed' THEN 1 ELSE 0 END), 0) AS claimed_items,
                COALESCE(SUM(CASE WHEN status = 'resolved' THEN 1 ELSE 0 END), 0) AS resolved_items
            FROM items;
            """
        ).fetchone()

        claim_stats = conn.execute(
            """
            SELECT
                COALESCE(SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END), 0) AS pending_claims,
                COALESCE(SUM(CASE WHEN status = 'approved' THEN 1 ELSE 0 END), 0) AS approved_claims
            FROM claims;
            """
        ).fetchone()

        student_row = conn.execute(
            "SELECT COUNT(*) AS student_count FROM users WHERE role = 'student';"
        ).fetchone()

        claims = conn.execute(
            """
            SELECT
                claims.*,
                items.title AS item_title,
                items.item_type AS item_type,
                items.status AS item_status,
                users.full_name AS claimant_name,
                users.student_id AS claimant_student_id,
                users.email AS claimant_email
            FROM claims
            JOIN items ON claims.item_id = items.id
            JOIN users ON claims.claimant_id = users.id
            ORDER BY
                CASE WHEN claims.status = 'pending' THEN 0 ELSE 1 END,
                claims.created_at DESC,
                claims.id DESC;
            """
        ).fetchall()

        items = conn.execute(
            """
            SELECT
                items.*,
                users.full_name AS reporter_name,
                users.student_id AS reporter_student_id,
                COUNT(claims.id) AS claim_count
            FROM items
            JOIN users ON items.user_id = users.id
            LEFT JOIN claims ON items.id = claims.item_id
            GROUP BY items.id
            ORDER BY items.created_at DESC, items.id DESC;
            """
        ).fetchall()
    finally:
        conn.close()

    stats = {
        "total_items": item_stats["total_items"],
        "lost_count": item_stats["lost_count"],
        "found_count": item_stats["found_count"],
        "open_items": item_stats["open_items"],
        "claimed_items": item_stats["claimed_items"],
        "resolved_items": item_stats["resolved_items"],
        "pending_claims": claim_stats["pending_claims"],
        "approved_claims": claim_stats["approved_claims"],
        "student_count": student_row["student_count"],
    }

    return render_template(
        "admin_dashboard.html",
        stats=stats,
        claims=claims,
        items=items,
    )


@app.route("/admin/claim/<int:claim_id>/approve", methods=["POST"])
@admin_required
def approve_claim(claim_id):
    """Approve a pending claim, mark the item as claimed, and reject competing pending claims."""
    admin_note = request.form.get("admin_note", "").strip()

    conn = get_db_connection()
    try:
        claim = conn.execute(
            "SELECT * FROM claims WHERE id = ?;", (claim_id,)
        ).fetchone()

        if claim is None:
            flash("Claim request not found.", "error")
            return redirect(url_for("admin_dashboard"))

        conn.execute(
            "UPDATE claims SET status = 'approved', admin_note = ? WHERE id = ?;",
            (admin_note or "Approved by CampusConnect Admin.", claim_id),
        )
        conn.execute(
            "UPDATE items SET status = 'claimed' WHERE id = ?;",
            (claim["item_id"],),
        )
        # Close any other pending claims for the same item so only one claimant is approved.
        conn.execute(
            """
            UPDATE claims
            SET status = 'rejected',
                admin_note = 'Another claim was approved for this item.'
            WHERE item_id = ? AND id != ? AND status = 'pending';
            """,
            (claim["item_id"], claim_id),
        )
        conn.commit()
    finally:
        conn.close()

    flash("Claim approved and item marked as Claimed.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/claim/<int:claim_id>/reject", methods=["POST"])
@admin_required
def reject_claim(claim_id):
    """Reject a pending claim request with an optional admin explanation."""
    admin_note = request.form.get("admin_note", "").strip()

    conn = get_db_connection()
    try:
        claim = conn.execute(
            "SELECT * FROM claims WHERE id = ?;", (claim_id,)
        ).fetchone()

        if claim is None:
            flash("Claim request not found.", "error")
            return redirect(url_for("admin_dashboard"))

        conn.execute(
            "UPDATE claims SET status = 'rejected', admin_note = ? WHERE id = ?;",
            (admin_note or "Verification details did not match.", claim_id),
        )
        conn.commit()
    finally:
        conn.close()

    flash("Claim request rejected.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/item/<int:item_id>/resolve", methods=["POST"])
@admin_required
def resolve_item(item_id):
    """Mark an item as resolved after handover/return."""
    conn = get_db_connection()
    try:
        conn.execute(
            "UPDATE items SET status = 'resolved' WHERE id = ?;", (item_id,)
        )
        conn.commit()
    finally:
        conn.close()

    flash("Item marked as Resolved.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/item/<int:item_id>/reopen", methods=["POST"])
@admin_required
def reopen_item(item_id):
    """Reopen a resolved or claimed item back to 'open' status."""
    conn = get_db_connection()
    try:
        conn.execute(
            "UPDATE items SET status = 'open' WHERE id = ?;", (item_id,)
        )
        conn.commit()
    finally:
        conn.close()

    flash("Item reopened.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/item/<int:item_id>/delete", methods=["POST"])
@admin_required
def delete_item(item_id):
    """Delete an item report (and remove its uploaded photo file if present)."""
    conn = get_db_connection()
    try:
        item = conn.execute(
            "SELECT * FROM items WHERE id = ?;", (item_id,)
        ).fetchone()

        if item is None:
            flash("Item not found.", "error")
            return redirect(url_for("admin_dashboard"))

        image_path = item["image_path"]
        conn.execute("DELETE FROM items WHERE id = ?;", (item_id,))
        conn.commit()
    finally:
        conn.close()

    # Clean up the local image file inside static/uploads if it exists.
    if image_path:
        full_image_path = os.path.join(BASE_DIR, "static", image_path)
        if os.path.isfile(full_image_path):
            os.remove(full_image_path)

    flash("Item report deleted.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/logout")
def logout():
    """Sign out the current user by clearing their session."""
    session.clear()
    flash("You have been signed out.", "info")
    return redirect(url_for("home"))


if __name__ == "__main__":
    # Start the Flask development server for local testing.
    app.run(debug=True)
