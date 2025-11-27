from flask import Blueprint, jsonify, render_template, request, Response, session, send_from_directory, redirect, url_for
from . import db
from .models import User, Account, Transaction, seed_demo_data
from .services.crypto import secure_exchange
from sqlalchemy import and_
import os
import time

bp = Blueprint('routes', __name__)


@bp.before_app_request
def ensure_db_seeded():
    # Create tables and seed if needed on first request
    # This is idempotent and cheap
    db.create_all()
    seed_demo_data()


@bp.route('/')
def index():
    # Redirect unauthenticated users to login page
    if not get_current_user():
        return redirect(url_for('routes.login_page'))
    return render_template('index.html')


@bp.route('/login', methods=['GET'])
def login_page():
    # If already logged in, go to dashboard
    if get_current_user():
        return redirect(url_for('routes.index'))
    return render_template('login.html')


@bp.route('/favicon.ico')
def favicon():
    return Response(status=204)


@bp.route('/app.js')
def app_js():
    # Serve the static JS at the same path as original
    static_folder = os.path.join(bp.root_path, 'static')
    return send_from_directory(static_folder, 'app.js', mimetype='application/javascript')


# -------------------------
# Helper functions
# -------------------------

def set_current_user(user_id: int | None):
    session['user_id'] = user_id


def get_current_user() -> User | None:
    uid = session.get('user_id')
    if not uid:
        return None
    return User.query.get(uid)


def _inc_session_counter(key: str) -> int:
    """Increment a counter in session and return the new value."""
    val = int(session.get(key, 0)) + 1
    session[key] = val
    return val

def _get_session_counter(key: str) -> int:
    return int(session.get(key, 0))


@bp.route('/logout', methods=['POST'])
def api_logout():
    set_current_user(None)
    return jsonify({"ok": True})


@bp.route('/me/accounts', methods=['GET'])
def api_my_accounts():
    user = get_current_user()
    if not user:
        return jsonify({"ok": False, "accounts": [], "default": None}), 401
    accounts = Account.query.filter_by(user_id=user.id).order_by(Account.id.asc()).all()
    acc_list = [{"account_no": a.account_no, "balance": float(a.balance)} for a in accounts]
    default = acc_list[0]["account_no"] if acc_list else None
    return jsonify({"ok": True, "accounts": acc_list, "default": default})


@bp.route('/me/transactions', methods=['GET'])
def api_my_transactions():
    user = get_current_user()
    if not user:
        return jsonify({"ok": False, "transactions": []}), 401
    try:
        limit = int(request.args.get('limit', 10))
    except Exception:
        limit = 10

    # Get user's account IDs
    user_accounts = Account.query.with_entities(Account.id, Account.account_no).filter_by(user_id=user.id).all()
    user_account_ids = {row.id for row in user_accounts}
    account_id_to_no = {row.id: row.account_no for row in user_accounts}

    # Fetch recent transactions where user is sender or receiver
    q = Transaction.query.order_by(Transaction.created_at.desc())
    txns = []
    for t in q:
        if (t.from_account_id and t.from_account_id in user_account_ids) or (t.to_account_id and t.to_account_id in user_account_ids):
            txns.append(t)
            if len(txns) >= limit:
                break

    out = []
    for t in txns:
        out.append({
            "id": t.id,
            "amount": float(t.amount),
            "created_at": t.created_at.isoformat(),
            "from": account_id_to_no.get(t.from_account_id),
            "to": account_id_to_no.get(t.to_account_id) or _account_no_by_id(t.to_account_id),
        })

    return jsonify({"ok": True, "transactions": out})


def _account_no_by_id(acc_id: int | None) -> str | None:
    if not acc_id:
        return None
    a = Account.query.get(acc_id)
    return a.account_no if a else None


# -------------------------
# Dev utilities (safe for demo)
# -------------------------

@bp.route('/dev/topup', methods=['POST'])
def dev_topup_all_accounts():
    """Top up all accounts by a specified amount. Requires a logged-in session.
    Payload: { "amount": 1000 }
    """
    user = get_current_user()
    if not user:
        return jsonify({"ok": False, "status": "Unauthorized"}), 401
    payload = request.get_json(force=True) or {}
    try:
        amount = float(payload.get('amount', 1000))
    except Exception:
        amount = 1000.0
    if amount <= 0:
        return jsonify({"ok": False, "status": "Amount must be positive"}), 400
    accts = Account.query.all()
    for a in accts:
        a.balance = float(a.balance) + amount
    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"ok": False, "status": "Database error"}), 500
    return jsonify({"ok": True, "status": f"Topped up {len(accts)} accounts by {amount:.2f}", "count": len(accts), "amount": amount})


@bp.route('/me', methods=['GET'])
def api_me():
    user = get_current_user()
    if not user:
        return jsonify({"ok": False}), 401
    # Policy label is static per current implementation
    policy_label = 'Per-Operation Policy'
    return jsonify({"ok": True, "username": user.username, "policy": policy_label})


@bp.route('/me/payees', methods=['GET'])
def api_my_payees():
    user = get_current_user()
    if not user:
        return jsonify({"ok": False, "payees": []}), 401
    # Build a list of other users' accounts with owner username
    others = (
        db.session.query(Account.account_no, User.username)
        .join(User, Account.user_id == User.id)
        .filter(Account.user_id != user.id)
        .order_by(User.username.asc(), Account.account_no.asc())
        .all()
    )
    payees = [{"account_no": acc_no, "name": uname} for (acc_no, uname) in others]
    return jsonify({"ok": True, "payees": payees})


# -------------------------
# API endpoints (same paths)
# -------------------------

@bp.route('/login', methods=['POST'])
def api_login():
    payload = request.get_json(force=True) or {}
    user = payload.get('user', '')
    pw = payload.get('pass', '')
    eve = bool(payload.get('eve', False))
    eve_prob = float(payload.get('eve_prob', 0.2))

    u = User.query.filter_by(username=user).first()
    ok = bool(u and u.check_password(pw))

    logs: list[str] = []
    logs.append(f"[Login] attempt for '{user}': {'OK' if ok else 'FAILED'}")
    if ok and u:
        # Per-operation policy: login retry-then-block (2 retries)
        set_current_user(u.id)
        message = f"LOGIN:{user}:{int(time.time())}"
        cipher_hex, _, sec_logs = secure_exchange(message, eve, eve_prob)
        logs.extend(["[Login Secure Exchange]"] + sec_logs)
        attempts = 0
        while cipher_hex == '' and attempts < 2:
            attempts += 1
            cipher_hex, _, sec_logs2 = secure_exchange(message, eve, eve_prob)
            logs.extend([f"[Login Secure Exchange Retry {attempts}]"] + sec_logs2)
        if cipher_hex == '':
            # Block login
            set_current_user(None)
            ok = False
            logs.append('[Security] Login blocked due to failed key establishment (QKD).')
    else:
        set_current_user(None)
    return jsonify({"ok": ok, "logs": logs})


@bp.route('/balance', methods=['POST'])
def api_balance():
    payload = request.get_json(force=True) or {}
    account_no = payload.get('account', '')
    eve = bool(payload.get('eve', False))
    eve_prob = float(payload.get('eve_prob', 0.2))

    user = get_current_user()
    logs: list[str] = []

    if not user:
        msg = 'Not logged in'
        logs.append(f"[Balance] Error: {msg}")
        return jsonify({"ok": False, "balance": 0.0, "status": msg, "logs": logs})

    # If account not provided, use user's first account as default
    if not account_no:
        first_acct = Account.query.filter_by(user_id=user.id).order_by(Account.id.asc()).first()
        if not first_acct:
            msg = 'No accounts found for user'
            logs.append(f"[Balance] Error: {msg}")
            return jsonify({"ok": False, "balance": 0.0, "status": msg, "logs": logs})
        account_no = first_acct.account_no
        acct = first_acct
    else:
        acct = Account.query.filter_by(account_no=account_no, user_id=user.id).first()
    if not acct:
        msg = 'Account not found or access denied'
        logs.append(f"[Balance] Error: {msg}")
        return jsonify({"ok": False, "balance": 0.0, "status": msg, "logs": logs})

    # Per-operation policy for balance: audit-first, then soft-block in session
    message = f"BALANCE_REQUEST:{account_no}:{int(time.time())}"
    cipher_hex, _, sec_logs = secure_exchange(message, eve, eve_prob)
    logs.extend(["[Balance Secure Exchange]"] + sec_logs)
    if cipher_hex == '':
        fail_count = _inc_session_counter('qkd_balance_fail_count')
        if fail_count >= 2:
            status = 'Security check failed (QKD). Please sign in again.'
            logs.append('[Security] Balance blocked due to repeated failed key establishment (QKD). Forcing logout.')
            # Auto-logout on repeated failures to force a fresh handshake
            set_current_user(None)
            return jsonify({"ok": False, "balance": 0.0, "status": status, "logs": logs, "security_warning": True, "force_logout": True})
        else:
            logs.append('[Security] Balance allowed with warning (first QKD failure this session).')
            warn = True
    else:
        # Reset counter on success
        session['qkd_balance_fail_count'] = 0
        warn = False

    bal = float(acct.balance)
    logs.append(f"[Balance] {account_no} = {bal:.2f}")
    status = f"Balance of {account_no}: {bal:.2f}" + (" (security warning)" if warn else "")
    return jsonify({"ok": True, "balance": bal, "status": status, "logs": logs, "security_warning": warn})


@bp.route('/transfer', methods=['POST'])
def api_transfer():
    payload = request.get_json(force=True) or {}
    from_acc_no = payload.get('from_acc', '')
    to_acc_no = payload.get('to_acc', '')
    try:
        amount = float(payload.get('amount', 0))
    except Exception:
        amount = 0.0
    eve = bool(payload.get('eve', False))
    eve_prob = float(payload.get('eve_prob', 0.2))

    user = get_current_user()
    logs: list[str] = []

    if not user:
        msg = 'Not logged in'
        logs.append(f"[Transfer] Error: {msg}")
        return jsonify({"ok": False, "status": msg, "logs": logs})

    if amount <= 0:
        msg = 'Amount must be positive'
        logs.append(f"[Transfer] Error: {msg}")
        return jsonify({"ok": False, "status": msg, "logs": logs})

    # Use default source account if not provided
    if not from_acc_no:
        first_acct = Account.query.filter_by(user_id=user.id).order_by(Account.id.asc()).first()
        if not first_acct:
            msg = 'No accounts found for user'
            logs.append(f"[Transfer] Error: {msg}")
            return jsonify({"ok": False, "status": msg, "logs": logs})
        a_from = first_acct
        from_acc_no = first_acct.account_no
    else:
        a_from = Account.query.filter_by(account_no=from_acc_no, user_id=user.id).first()
    a_to = Account.query.filter_by(account_no=to_acc_no).first()

    if not a_from or not a_to:
        msg = 'Invalid account'
        logs.append(f"[Transfer] Error: {msg}")
        return jsonify({"ok": False, "status": msg, "logs": logs})

    if a_from.balance < amount:
        msg = 'Insufficient funds'
        logs.append(f"[Transfer] Error: {msg}")
        return jsonify({"ok": False, "status": msg, "logs": logs})
    # Per-operation policy for transfer: retry-then-strict BEFORE moving funds
    message = f"TRANSFER:{from_acc_no}->{to_acc_no}:{amount:.2f}:{int(time.time())}"
    cipher_hex, _, sec_logs = secure_exchange(message, eve, eve_prob)
    logs.extend(["[Transfer Secure Exchange]"] + sec_logs)
    attempts = 0
    while cipher_hex == '' and attempts < 2:
        attempts += 1
        cipher_hex, _, sec_logs2 = secure_exchange(message, eve, eve_prob)
        logs.extend([f"[Transfer Secure Exchange Retry {attempts}]"] + sec_logs2)
    if cipher_hex == '':
        msg = 'Security check failed (QKD). Transfer blocked. Please sign in again.'
        logs.append('[Security] Transfer blocked due to failed key establishment (QKD). Forcing logout.')
        # Auto-logout on transfer security failure
        set_current_user(None)
        return jsonify({"ok": False, "status": msg, "logs": logs, "force_logout": True})

    # Perform transfer atomically
    try:
        a_from.balance -= amount
        a_to.balance += amount
        txn = Transaction(from_account_id=a_from.id, to_account_id=a_to.id, amount=amount)
        db.session.add(txn)
        db.session.commit()
    except Exception as e:
        db.session.rollback()
        msg = 'Transfer failed'
        logs.append(f"[Transfer] Error: {msg}: {e}")
        return jsonify({"ok": False, "status": msg, "logs": logs})

    msg = 'Transfer successful'
    logs.append(f"[Transfer] {msg} ({from_acc_no} -> {to_acc_no}: {amount:.2f})")
    status = f"{msg} ({from_acc_no} -> {to_acc_no}: {amount:.2f})"

    return jsonify({"ok": True, "status": status, "logs": logs})
