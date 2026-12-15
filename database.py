"""
database.py - SQLite database setup and helper functions for CampusConnect.

This module handles:
1. Connecting to the local SQLite database file (`campusconnect.db`).
2. Creating the `users`, `items`, and `claims` tables if they do not exist.
3. Creating one secure default admin account on first startup without
   hardcoding a plain-text password in the source code.
"""

import os
import secrets
import sqlite3
from werkzeug.security import generate_password_hash

# Store the SQLite database file right inside the CampusConnect project folder.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE_PATH = os.path.join(BASE_DIR, "campusconnect.db")


def get_db_connection():
    """Create and return a SQLite connection with dictionary-like row access."""
    conn = sqlite3.connect(DATABASE_PATH)
    # Row factory lets us access columns by name (e.g., row["email"]) instead of index.
    conn.row_factory = sqlite3.Row
    # SQLite disables foreign key checks by default; enable them for data integrity.
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def create_tables(conn):
    """Create the core CampusConnect tables if they do not already exist."""
    cursor = conn.cursor()

    # 1. Users table: stores both students and administrators.
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            student_id TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """
    )

    # 2. Items table: stores both lost and found item reports.
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            item_type TEXT NOT NULL CHECK (item_type IN ('lost', 'found')),
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT NOT NULL,
            event_date TEXT NOT NULL,
            image_path TEXT,
            status TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'claimed', 'resolved')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
        );
        """
    )

    # 3. Claims table: stores student requests to claim a reported item.
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            claimant_id INTEGER NOT NULL,
            proof_details TEXT NOT NULL,
            contact_phone TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected')),
            admin_note TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (item_id) REFERENCES items (id) ON DELETE CASCADE,
            FOREIGN KEY (claimant_id) REFERENCES users (id) ON DELETE CASCADE
        );
        """
    )

    conn.commit()


def seed_default_admin(conn):
    """
    Create a default admin account if no admin exists yet.

    Security note:
    - No plain-text password is ever stored in this file.
    - Set the `CAMPUSCONNECT_ADMIN_PASSWORD` environment variable before starting
      the app if you want to choose your own initial password.
    - If that environment variable is not set, a strong random temporary
      password is generated once and printed in the terminal.
    """
    cursor = conn.cursor()

    # Check whether an admin account already exists so we only seed once.
    existing_admin = cursor.execute(
        "SELECT id FROM users WHERE role = 'admin' LIMIT 1;"
    ).fetchone()

    if existing_admin is not None:
        return

    admin_email = os.environ.get(
        "CAMPUSCONNECT_ADMIN_EMAIL", "admin@campusconnect.edu"
    )
    admin_password = os.environ.get("CAMPUSCONNECT_ADMIN_PASSWORD")
    is_generated_password = False

    # Generate a random one-time password if none was supplied via environment variable.
    if not admin_password:
        admin_password = secrets.token_urlsafe(12)
        is_generated_password = True

    # Always hash passwords before saving them to the database.
    password_hash = generate_password_hash(admin_password)

    cursor.execute(
        """
        INSERT INTO users (full_name, student_id, email, password_hash, role)
        VALUES (?, ?, ?, ?, 'admin');
        """,
        ("CampusConnect Admin", "ADMIN-001", admin_email, password_hash),
    )
    conn.commit()

    if is_generated_password:
        print(
            "[CampusConnect] Default admin account created.\n"
            f"  Email: {admin_email}\n"
            f"  Temporary Password: {admin_password}\n"
            "  (Save this password or set CAMPUSCONNECT_ADMIN_PASSWORD before first run.)"
        )
    else:
        print(
            f"[CampusConnect] Default admin account created for {admin_email} "
            "using CAMPUSCONNECT_ADMIN_PASSWORD."
        )


def init_db():
    """Initialize the SQLite database by creating tables and seeding the admin."""
    conn = get_db_connection()
    try:
        create_tables(conn)
        seed_default_admin(conn)
    finally:
        # Always close the connection, even if an error happens.
        conn.close()


# Allows initializing the database directly by running: python database.py
if __name__ == "__main__":
    init_db()
    print(f"[CampusConnect] Database initialized at: {DATABASE_PATH}")
