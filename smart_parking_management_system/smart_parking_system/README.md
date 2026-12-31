# Smart Parking Management System

A beginner-friendly Python Flask application using SQLite.

## Features
- Dashboard showing total, occupied and available parking slots
- Register vehicles and allocate available parking slots
- Prevent duplicate active parking records for the same registration number
- View and search parking records
- Check vehicles out and record parking fees
- Automatically release a slot after checkout
- Seeds 20 parking slots the first time the app runs

## Run locally
1. Install Python 3.10 or later.
2. Open a terminal in this folder.
3. Create and activate a virtual environment (recommended):
   - Windows: `py -m venv venv` then `venv\Scripts\activate`
   - macOS/Linux: `python3 -m venv venv` then `source venv/bin/activate`
4. Install dependencies: `pip install -r requirements.txt`
5. Start the application: `python app.py`
6. Open `http://127.0.0.1:5000` in your browser.

The `parking.db` database is created automatically in this folder.

## Important
This is a learning/demo project. Before production use, add user authentication and role permissions,
CSRF protection, stronger validation, secure secret-key configuration, backups, audit logs and
proper payment integration. The checkout fee is entered by the operator; the app does not process
mobile-money or card payments.
