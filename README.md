# CampusConnect – Smart Lost and Found Management System

**CampusConnect** is a beginner-friendly web application for college students to report lost or found items on campus, search listings by category and location, submit ownership claim requests, and manage verifications through an Admin Dashboard.

## Tech Stack

* **Backend:** Python, Flask, Werkzeug (password hashing & secure uploads)
* **Database:** SQLite (`campusconnect.db`, auto-initialized on startup)
* **Frontend:** HTML5, CSS3 (White, Blue & Light Purple theme), Vanilla JavaScript

## Key Features

1. **Student Registration & Login**
   * Register with full name, student ID, college email, and hashed password.
   * Role-based session authentication for students and admins.
2. **Lost & Found Item Reporting**
   * Report lost or found items with category, date, campus location, description, and optional photo upload (live JS image preview).
3. **Search & Filtering**
   * Filter items by keyword (title, description, location), report type (`Lost` / `Found`), category, and status (`Open` / `Claimed` / `Resolved`).
4. **Claim Requests & My Activity**
   * Submit ownership proof and contact details on open items.
   * Track reported items and claim approval status in **My Activity**.
5. **Admin Dashboard**
   * Summary metrics (total items, pending claims, resolved items, registered students).
   * Approve or reject pending claims with optional admin notes.
   * Mark items as resolved, reopen items, or delete reports.

## Project Structure

```text
CampusConnect/
├── app.py                     # Main Flask app & all routes
├── database.py                # SQLite setup, tables & secure admin seeding
├── requirements.txt           # Python dependencies
├── static/
│   ├── css/style.css          # White, blue & light-purple responsive styles
│   ├── js/main.js             # Navbar toggle, image preview & form helpers
│   └── uploads/               # Uploaded item photos
└── templates/
    ├── base.html              # Shared navbar, alerts & footer
    ├── index.html             # Home page, search & item cards
    ├── login.html             # Login page
    ├── register.html          # Student registration page
    ├── report_item.html       # Lost/Found item report form
    ├── item_detail.html       # Item details & claim request form
    ├── my_activity.html       # Student reports & claim status tracker
    └── admin_dashboard.html   # Admin moderation dashboard
```

## How to Run Locally

1. Install dependencies:
   ```powershell
   python -m pip install -r requirements.txt
   ```
2. Start the Flask server:
   ```powershell
   python app.py
   ```
3. On first startup, `campusconnect.db` is created automatically and a default admin account (`admin@campusconnect.edu`) is seeded with a generated temporary password printed in the terminal (or you can set `CAMPUSCONNECT_ADMIN_PASSWORD` beforehand).
4. Open `http://127.0.0.1:5000` in your browser.
