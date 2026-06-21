# AZB Colony — Resident Billing Software

A web-based billing management system for AZB Colony. Built with Python/Flask on the backend and plain HTML/CSS/JavaScript on the frontend, with SQLite for storage.

---

## Features

### Authentication & Access Control
- Login-based access — all pages are protected
- Two roles: **Admin** and **User**
- Admin can add and manage user accounts and change any user's password
- Users can change their own password via the Profile page

### Resident Management
- Add new residents with meter details (meter number, phase, connection date, street)
- Each resident gets a unique serial number
- Edit resident profiles (admin only)

### Billing
- Add monthly bills per resident — tracks previous/present readings, units consumed, unit rate, line losses, arrears, other charges, and after-due charges
- **Current bill** = units × rate + line losses + arrears + other charges
- **Payable after due** = current bill + after-due charges
- Reading date and issue date default to today
- Arrears auto-suggested from the previous unpaid bill when adding a new one

### Search Records
- Search by resident name (partial match) or serial number
- Full bill history per resident
- Admin sees Edit, Delete, and Mark Clear buttons; regular users see read-only view
- Payment status badge on every bill: **Paid**, **Partially Paid**, **Unpaid**, **Cleared**

### Pay Bill
- Search resident and view all bills with outstanding balances
- Shows **Arrears**, **Current Bill**, **Amount Due** (auto-switches to payable-after-due if past due date), **Paid So Far**, and **Remaining**
- Enter any partial or full payment — cumulative across multiple sessions
- Fully paid bills hide the payment input automatically
- **Total payable** summary row appears when any balance remains
- Admin can **Mark Clear** to fully settle a bill and prevent arrears carry-forward

### User Management (Admin only)
- Add new users with username, password, and role
- Change any user's password without needing the old one
- Delete users (cannot delete own account)

---

## Tech Stack

| Layer    | Technology |
|----------|-----------|
| Backend  | Python 3, Flask, Flask-CORS |
| Database | SQLite (via Python `sqlite3`) |
| Frontend | Vanilla HTML, CSS, JavaScript (no frameworks) |
| Auth     | Flask server-side sessions (cookie-based) |

---

## Running Locally

**Prerequisites:** Python 3.8+

```bash
# 1. Create and activate virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Start the server
python server.py
```

Open **http://127.0.0.1:5000** in your browser.

**Default admin credentials**
- Username: `Hamza`
- Password: `123`

> Change the password after first login via the Profile page.

---

## Project Structure

```
├── server.py            # Flask backend — API routes, DB init, auth
├── auth.js              # Shared frontend auth utility (requireAuth, logout)
├── styles.css           # Shared stylesheet
├── landing.html         # Main menu (post-login)
├── login.html           # Login page
├── add-resident.html    # Add a new resident
├── index.html           # Add a new bill for an existing resident
├── search.html          # Search and view records
├── pay-bill.html        # Record payments against bills
├── edit-record.html     # Edit an existing record (admin only)
├── profile.html         # Change own password
├── manage-users.html    # User management (admin only)
└── requirements.txt     # Python dependencies
```

---

## Notes

- The database (`billing.db`) is created automatically on first run and is excluded from version control.
- Serial numbers are assigned sequentially and preserved across edits.
- Sessions expire when the browser is closed.
