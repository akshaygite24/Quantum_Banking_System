# Quantum-Secure Banking (Professionalized)

A Flask web app demonstrating a simple banking system with a simulated BB84 QKD and One-Time Pad (OTP) for secure message logging.

## Features

- Login, balance inquiry, and fund transfer between accounts.
- Quantum key distribution (BB84, simulated) and OTP encryption preserved from the original implementation.
- SQLite database via SQLAlchemy. Demo data is seeded automatically (users: `alice/password123`, `bob/qbank!2025`; accounts: `A001`, `A002` for Alice; `B001` for Bob).

## Project Structure

```
Quantum_Banking_System/
├── app/
│   ├── __init__.py         # Flask app factory and extension setup
│   ├── models.py           # SQLAlchemy models and seeding
│   ├── routes.py           # Blueprints with API endpoints and pages
│   ├── services/
│   │   └── crypto.py       # BB84 + OTP (unchanged logic)
│   ├── templates/
│   │   └── index.html      # Main UI
│   └── static/
│       └── app.js          # Frontend JS
├── run.py                  # Entry point
├── requirements.txt        # Dependencies
└── README.md               # This file
```

## Setup

1. Create a virtual environment (recommended):

```bash
python -m venv .venv
. .venv/Scripts/activate  # on Windows PowerShell: .venv\Scripts\Activate.ps1
```

2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the app:

```bash
python run.py
```

4. Open the browser at:

```
http://127.0.0.1:5000
```

## Notes

- The database file `bank.db` is created in the project root on first run, and demo data is auto-seeded.
- Endpoints and UI remain the same as the original single-file version: `/`, `/app.js`, `/login`, `/balance`, `/transfer`.
- The quantum crypto code in `app/services/crypto.py` is preserved with the same logic and function names.
