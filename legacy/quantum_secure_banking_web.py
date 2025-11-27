"""
Quantum-Secure Banking Transaction System (Web)
- Single-file Flask app serving an HTML/CSS/JS frontend.
- Implements BB84 QKD (simulated), OTP encryption, and simple banking ops.

Run:
  pip install flask
  python quantum_secure_banking_web.py

Then open http://127.0.0.1:5000 in your browser.
"""

import random
import time
from dataclasses import dataclass
from typing import List, Tuple
from flask import Flask, request, jsonify, render_template_string, Response

# ==========================
# BB84 + Eve Simulation (same logic as desktop version)
# ==========================

@dataclass
class BB84Result:
    sifted_key: List[int]
    qber: float
    eve_detected: bool
    kept_fraction: float


def bb84_round(n_qubits: int = 256, eve_present: bool = False, eve_intercept_prob: float = 0.2,
               detection_threshold: float = 0.11) -> BB84Result:
    alice_bits = [random.randint(0, 1) for _ in range(n_qubits)]
    alice_bases = [random.randint(0, 1) for _ in range(n_qubits)]  # 0: Z, 1: X
    bob_bases = [random.randint(0, 1) for _ in range(n_qubits)]

    eve_bases = [random.randint(0, 1) for _ in range(n_qubits)] if eve_present else [0] * n_qubits

    bob_results: List[int] = []

    for i in range(n_qubits):
        a_bit = alice_bits[i]
        a_basis = alice_bases[i]
        b_basis = bob_bases[i]

        eve_intercepts = eve_present and (random.random() < eve_intercept_prob)
        if eve_intercepts:
            e_basis = eve_bases[i]
            if e_basis == a_basis:
                e_measured = a_bit
            else:
                e_measured = random.randint(0, 1)
            if b_basis == e_basis:
                b_measured = e_measured
            else:
                b_measured = random.randint(0, 1)
        else:
            if b_basis == a_basis:
                b_measured = a_bit
            else:
                b_measured = random.randint(0, 1)

        bob_results.append(b_measured)

    sift_positions = [i for i, (ab, bb) in enumerate(zip(alice_bases, bob_bases)) if ab == bb]
    kept_fraction = len(sift_positions) / max(1, n_qubits)

    alice_sifted = [alice_bits[i] for i in sift_positions]
    bob_sifted = [bob_results[i] for i in sift_positions]

    if len(alice_sifted) == 0:
        qber = 0.0
    else:
        errors = sum(1 for a, b in zip(alice_sifted, bob_sifted) if a != b)
        qber = errors / len(alice_sifted)

    eve_detected = qber > detection_threshold
    return BB84Result(sifted_key=alice_sifted, qber=qber, eve_detected=eve_detected, kept_fraction=kept_fraction)


def gather_key_bits(need_bits: int, eve_present: bool, eve_intercept_prob: float,
                     detection_threshold: float = 0.11, max_rounds: int = 50) -> Tuple[List[int], List[str]]:
    logs: List[str] = []
    collected: List[int] = []
    rounds = 0

    while len(collected) < need_bits and rounds < max_rounds:
        rounds += 1
        n_qubits = max(64, (need_bits - len(collected)) * 2)
        result = bb84_round(n_qubits, eve_present=eve_present, eve_intercept_prob=eve_intercept_prob,
                            detection_threshold=detection_threshold)
        logs.append(f"Round {rounds}: qubits={n_qubits}, kept={int(result.kept_fraction*n_qubits)} (~{result.kept_fraction:.2%}), "
                    f"QBER={result.qber:.2%}, eve_detected={result.eve_detected}")
        if not result.eve_detected:
            take = min(len(result.sifted_key), need_bits - len(collected))
            collected.extend(result.sifted_key[:take])
        else:
            logs.append("  Discarding round due to high QBER (possible Eve).")

    if len(collected) < need_bits:
        logs.append("Failed to gather enough key bits within max rounds. Using whatever collected, may cause encryption failure.")

    return collected[:need_bits], logs


# ==========================
# Bit/byte helpers + OTP
# ==========================

def bits_from_bytes(data: bytes) -> List[int]:
    bits: List[int] = []
    for byte in data:
        for i in range(8):
            bits.append((byte >> (7 - i)) & 1)
    return bits


def bytes_from_bits(bits: List[int]) -> bytes:
    if len(bits) % 8 != 0:
        bits = bits + [0] * (8 - (len(bits) % 8))
    out = bytearray()
    for i in range(0, len(bits), 8):
        val = 0
        for j in range(8):
            val = (val << 1) | bits[i + j]
        out.append(val)
    return bytes(out)


def otp_xor(plaintext: bytes, key_bits: List[int]) -> bytes:
    pt_bits = bits_from_bytes(plaintext)
    if len(key_bits) < len(pt_bits):
        raise ValueError(f"Not enough key bits: need {len(pt_bits)}, have {len(key_bits)}")
    ct_bits = [p ^ k for p, k in zip(pt_bits, key_bits)]
    return bytes_from_bits(ct_bits)


# ==========================
# Banking operations (in-memory demo)
# ==========================

USERS = {
    "alice": "password123",
    "bob": "qbank!2025",
}

ACCOUNTS = {
    "A001": {"user": "alice", "balance": 1200.0},
    "A002": {"user": "alice", "balance": 450.0},
    "B001": {"user": "bob", "balance": 800.0},
}

CURRENT_USER = {
    "user": None
}


def login(user_id: str, password: str) -> bool:
    if user_id in USERS and USERS[user_id] == password:
        CURRENT_USER["user"] = user_id
        return True
    return False


def balance_inquiry(account_id: str) -> Tuple[bool, float, str]:
    user = CURRENT_USER["user"]
    if user is None:
        return False, 0.0, "Not logged in"
    acct = ACCOUNTS.get(account_id)
    if acct is None:
        return False, 0.0, "Account not found"
    if acct["user"] != user:
        return False, 0.0, "Access denied: account does not belong to current user"
    return True, float(acct["balance"]), "OK"


def transfer(from_acc: str, to_acc: str, amount: float) -> Tuple[bool, str]:
    user = CURRENT_USER["user"]
    if user is None:
        return False, "Not logged in"
    a_from = ACCOUNTS.get(from_acc)
    a_to = ACCOUNTS.get(to_acc)
    if a_from is None or a_to is None:
        return False, "Invalid account"
    if a_from["user"] != user:
        return False, "Access denied: source account not owned by current user"
    if amount <= 0:
        return False, "Amount must be positive"
    if a_from["balance"] < amount:
        return False, "Insufficient funds"
    a_from["balance"] -= amount
    a_to["balance"] += amount
    return True, "Transfer successful"


# ==========================
# Secure message wrapper using BB84 + OTP
# ==========================

def secure_exchange(message: str, eve_present: bool, eve_prob: float, detection_threshold: float = 0.11) -> Tuple[str, str, List[str]]:
    logs: List[str] = []
    pt = message.encode("utf-8")
    need_bits = len(pt) * 8

    logs.append(f"Gathering key bits for {need_bits} bits of plaintext...")
    key_bits, bb84_logs = gather_key_bits(need_bits, eve_present=eve_present, eve_intercept_prob=eve_prob,
                                          detection_threshold=detection_threshold)
    logs.extend(bb84_logs)

    try:
        ciphertext = otp_xor(pt, key_bits)
    except ValueError as e:
        logs.append(f"Encryption error: {e}")
        return "", "", logs

    cipher_hex = ciphertext.hex()
    recovered = otp_xor(ciphertext, key_bits)
    try:
        recovered_text = recovered.decode("utf-8")
    except Exception:
        recovered_text = "<decode error>"

    logs.append(f"Plaintext: {message}")
    logs.append(f"Ciphertext (hex): {cipher_hex}")
    logs.append(f"Decrypted: {recovered_text}")

    return cipher_hex, recovered_text, logs


# ==========================
# Flask app + inline HTML/CSS/JS
# ==========================

app = Flask(__name__)

INDEX_HTML = """
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Quantum-Secure Banking (BB84 + OTP)</title>
  <style>
    :root { --bg:#0f172a; --panel:#111827; --card:#1f2937; --text:#e5e7eb; --accent:#22d3ee; --accent2:#60a5fa; }
    * { box-sizing: border-box; }
    body { margin:0; font-family: system-ui, -apple-system, Segoe UI, Roboto, Helvetica, Arial, "Apple Color Emoji", "Segoe UI Emoji"; background: linear-gradient(160deg, var(--bg), #020617); color: var(--text); }
    header { padding: 24px; background: rgba(255,255,255,0.02); border-bottom: 1px solid rgba(255,255,255,0.06); backdrop-filter: blur(6px); position: sticky; top:0; z-index:10; }
    h1 { margin: 0; font-weight: 700; font-size: 22px; letter-spacing: .3px; }
    .container { max-width: 1100px; margin: 0 auto; padding: 24px; }
    .row { display: grid; grid-template-columns: 1fr; gap: 16px; }
    @media (min-width: 900px) { .row { grid-template-columns: 1fr 1fr; } }
    .card { background: linear-gradient(180deg, rgba(255,255,255,0.04), rgba(255,255,255,0.02)); border: 1px solid rgba(255,255,255,0.06); border-radius: 14px; padding: 16px; box-shadow: 0 10px 30px rgba(0,0,0,0.25) inset; }
    label { font-size: 13px; opacity: .9; }
    input[type="text"], input[type="password"], input[type="number"] { width: 100%; padding: 10px 12px; margin: 6px 0 12px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.12); background: #0b1220; color: var(--text); }
    .btn { display:inline-block; padding: 10px 14px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.12); color: var(--text); background: linear-gradient(90deg, var(--accent), var(--accent2)); color: #041016; font-weight: 700; cursor: pointer; transition: transform .05s ease; }
    .btn:hover { transform: translateY(-1px); }
    .controls { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
    .switch { display: inline-flex; align-items: center; gap: 8px; }
    .log { white-space: pre-wrap; background: #0b1220; min-height: 240px; padding: 12px; border-radius: 10px; border: 1px solid rgba(255,255,255,0.12); overflow: auto; }
    .badge { display:inline-block; padding: 2px 8px; border-radius: 999px; font-size: 12px; background: rgba(34,211,238,.15); border: 1px solid rgba(34,211,238,.45); color: #a5f3fc; }
    .status { margin-top: 8px; font-size: 13px; opacity: .85; }
  </style>
</head>
<body>
  <header>
    <div class="container">
      <h1>Quantum-Secure Banking (BB84 + OTP)</h1>
      <div class="status" id="status">Ready. Users: alice/password123, bob/qbank!2025. Accounts: A001,A002 (alice), B001 (bob)</div>
    </div>
  </header>
  <div class="container">
    <div class="row">
      <div class="card">
        <h3>Login</h3>
        <label>User ID</label>
        <input id="user" type="text" placeholder="alice" />
        <label>Password</label>
        <input id="pass" type="password" placeholder="password123" />
        <button class="btn" id="btn_login">Login</button>
        <div class="controls" style="margin-top:12px;">
          <label class="switch"><input id="eve" type="checkbox" /> Simulate Eve</label>
          <label>Intercept p: <span id="eve_val">0.20</span></label>
          <input id="eve_prob" type="range" min="0" max="1" step="0.01" value="0.20" oninput="document.getElementById('eve_val').innerText=this.value" />
        </div>
      </div>
      <div class="card">
        <h3>Operations</h3>
        <label>Account ID</label>
        <input id="acc" type="text" placeholder="A001" />
        <button class="btn" id="btn_balance">Check Balance</button>
        <hr style="border-color: rgba(255,255,255,0.1); margin:14px 0;" />
        <div class="controls">
          <div style="flex:1;">
            <label>From</label>
            <input id="from_acc" type="text" placeholder="A001" />
          </div>
          <div style="flex:1;">
            <label>To</label>
            <input id="to_acc" type="text" placeholder="B001" />
          </div>
          <div style="flex:1;">
            <label>Amount</label>
            <input id="amount" type="number" step="0.01" placeholder="100.00" />
          </div>
        </div>
        <button class="btn" id="btn_transfer">Transfer Money</button>
      </div>
    </div>

    <div class="card" style="margin-top:16px;">
      <h3>Logs</h3>
      <div class="log" id="log"></div>
    </div>
  </div>

  <script src="/app.js"></script>
  </body>
  </html>
"""

JS_CODE = """
(function(){
  function getEve(){ return { eve: document.getElementById('eve').checked, eve_prob: parseFloat(document.getElementById('eve_prob').value) }; }
  function appendLog(text){ var log = document.getElementById('log'); if(!log) return; log.textContent += text + "\\n\\n"; log.scrollTop = log.scrollHeight; }
  function setStatus(text){ var el = document.getElementById('status'); if(el) el.innerText = text; }
  function doLogin(){ appendLog('[UI] Login clicked'); var user=document.getElementById('user').value.trim(); var pass=document.getElementById('pass').value.trim(); var e=getEve(); fetch('/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user:user, pass:pass, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ if(d.ok) setStatus('Logged in as ' + user); else setStatus('Login failed'); var lines=d.logs||[]; if(!lines.length){lines=['[Login] No logs returned from server.'];} appendLog(lines.join('\\n')); appendLog('[Login debug] Raw response: ' + JSON.stringify(d)); }).catch(function(err){ appendLog('Login error: ' + (err&&err.message?err.message:err)); }); }
  function checkBalance(){ appendLog('[UI] Check Balance clicked'); var account=document.getElementById('acc').value.trim(); var e=getEve(); fetch('/balance',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({account:account, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ setStatus(d.status||''); var lines=d.logs||[]; if(!lines.length){lines=['[Balance] No logs returned from server.'];} appendLog(lines.join('\\n')); appendLog('[Balance debug] Raw response: ' + JSON.stringify(d)); }).catch(function(err){ appendLog('Balance error: ' + (err&&err.message?err.message:err)); }); }
  function doTransfer(){ appendLog('[UI] Transfer clicked'); var from_acc=document.getElementById('from_acc').value.trim(); var to_acc=document.getElementById('to_acc').value.trim(); var amount=parseFloat(document.getElementById('amount').value); var e=getEve(); fetch('/transfer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({from_acc:from_acc, to_acc:to_acc, amount:amount, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ setStatus(d.status||''); var lines=d.logs||[]; if(!lines.length){lines=['[Transfer] No logs returned from server.'];} appendLog(lines.join('\\n')); appendLog('[Transfer debug] Raw response: ' + JSON.stringify(d)); }).catch(function(err){ appendLog('Transfer error: ' + (err&&err.message?err.message:err)); }); }
  function bindHandlers(){ var bl=document.getElementById('btn_login'); var bb=document.getElementById('btn_balance'); var bt=document.getElementById('btn_transfer'); if(bl&&!bl._bound){ bl.addEventListener('click', doLogin); bl._bound=true;} if(bb&&!bb._bound){ bb.addEventListener('click', checkBalance); bb._bound=true;} if(bt&&!bt._bound){ bt.addEventListener('click', doTransfer); bt._bound=true;} window.doLogin=doLogin; window.checkBalance=checkBalance; window.doTransfer=doTransfer; appendLog('[Init] Event handlers bound'); }
  if(document.readyState==='loading'){ document.addEventListener('DOMContentLoaded', bindHandlers); } else { bindHandlers(); }
})();
"""

@app.after_request
def add_no_cache_headers(response):
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


@app.route("/")
def index():
    return render_template_string(INDEX_HTML)

@app.route('/favicon.ico')
def favicon():
    # Return 204 No Content to avoid browser requesting a missing favicon
    return Response(status=204)

# Serve JS as a separate resource to avoid inline parsing issues
JS_CODE = (
    "(function(){\n"
    "  function getEve(){ return { eve: document.getElementById('eve').checked, eve_prob: parseFloat(document.getElementById('eve_prob').value) }; }\n"
    "  function appendLog(text){ var log = document.getElementById('log'); if(!log) return; log.textContent += text + \"\\n\\n\"; log.scrollTop = log.scrollHeight; }\n"
    "  function setStatus(text){ var el = document.getElementById('status'); if(el) el.innerText = text; }\n"
    "  function appendSection(title, lines){ lines = Array.isArray(lines) ? lines : []; var out=''; out += '=== ' + title + ' ===\\n'; if(lines.length===0){ out += '(no logs)\\n'; } else { for(var i=0;i<lines.length;i++){ out += String(lines[i]) + '\\n'; } } out += '-----------------------------\\n'; return out; }\n"
    "  function doLogin(){ appendLog('[UI] Login clicked'); var user=document.getElementById('user').value.trim(); var pass=document.getElementById('pass').value.trim(); var e=getEve(); fetch('/login',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({user:user, pass:pass, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ if(d.ok) setStatus('Logged in as ' + user); else setStatus('Login failed'); var lines=d.logs||[]; if(!lines.length){lines=['[Login] No logs returned from server.'];} appendLog(appendSection('Login', lines)); }).catch(function(err){ appendLog('Login error: ' + (err&&err.message?err.message:err)); }); }\n"
    "  function checkBalance(){ appendLog('[UI] Check Balance clicked'); var account=document.getElementById('acc').value.trim(); var e=getEve(); fetch('/balance',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({account:account, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ setStatus(d.status||''); var lines=d.logs||[]; if(!lines.length){lines=['[Balance] No logs returned from server.'];} appendLog(appendSection('Balance', lines)); }).catch(function(err){ appendLog('Balance error: ' + (err&&err.message?err.message:err)); }); }\n"
    "  function doTransfer(){ appendLog('[UI] Transfer clicked'); var from_acc=document.getElementById('from_acc').value.trim(); var to_acc=document.getElementById('to_acc').value.trim(); var amount=parseFloat(document.getElementById('amount').value); var e=getEve(); fetch('/transfer',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({from_acc:from_acc, to_acc:to_acc, amount:amount, eve:e.eve, eve_prob:e.eve_prob})}).then(function(r){return r.json();}).then(function(d){ setStatus(d.status||''); var lines=d.logs||[]; if(!lines.length){lines=['[Transfer] No logs returned from server.'];} appendLog(appendSection('Transfer', lines)); }).catch(function(err){ appendLog('Transfer error: ' + (err&&err.message?err.message:err)); }); }\n"
    "  function bindHandlers(){ var bl=document.getElementById('btn_login'); var bb=document.getElementById('btn_balance'); var bt=document.getElementById('btn_transfer'); if(bl&&!bl._bound){ bl.addEventListener('click', doLogin); bl._bound=true;} if(bb&&!bb._bound){ bb.addEventListener('click', checkBalance); bb._bound=true;} if(bt&&!bt._bound){ bt.addEventListener('click', doTransfer); bt._bound=true;} window.doLogin=doLogin; window.checkBalance=checkBalance; window.doTransfer=doTransfer; appendLog('[Init] Event handlers bound'); }\n"
    "  if(document.readyState==='loading'){ document.addEventListener('DOMContentLoaded', bindHandlers); } else { bindHandlers(); }\n"
    "})();\n"
)

@app.route('/app.js')
def app_js():
    return Response(JS_CODE, mimetype='application/javascript')


@app.route("/login", methods=["POST"])
def api_login():
    payload = request.get_json(force=True)
    user = payload.get("user", "")
    pw = payload.get("pass", "")
    eve = bool(payload.get("eve", False))
    eve_prob = float(payload.get("eve_prob", 0.2))

    ok = login(user, pw)
    logs: List[str] = []
    logs.append(f"[Login] attempt for '{user}': {'OK' if ok else 'FAILED'}")
    if ok:
        message = f"LOGIN:{user}:{int(time.time())}"
        _, _, sec_logs = secure_exchange(message, eve, eve_prob)
        logs.extend(["[Login Secure Exchange]"] + sec_logs)
    return jsonify({"ok": ok, "logs": logs})


@app.route("/balance", methods=["POST"])
def api_balance():
    payload = request.get_json(force=True)
    account = payload.get("account", "")
    eve = bool(payload.get("eve", False))
    eve_prob = float(payload.get("eve_prob", 0.2))

    ok, bal, msg = balance_inquiry(account)
    logs: List[str] = []
    if ok:
        logs.append(f"[Balance] {account} = {bal:.2f}")
        message = f"BALANCE_REQUEST:{account}:{int(time.time())}"
        _, _, sec_logs = secure_exchange(message, eve, eve_prob)
        logs.extend(["[Balance Secure Exchange]"] + sec_logs)
        status = f"Balance of {account}: {bal:.2f}"
    else:
        logs.append(f"[Balance] Error: {msg}")
        status = msg
    return jsonify({"ok": ok, "balance": bal, "status": status, "logs": logs})


@app.route("/transfer", methods=["POST"])
def api_transfer():
    payload = request.get_json(force=True)
    from_acc = payload.get("from_acc", "")
    to_acc = payload.get("to_acc", "")
    amount = float(payload.get("amount", 0))
    eve = bool(payload.get("eve", False))
    eve_prob = float(payload.get("eve_prob", 0.2))

    ok, msg = transfer(from_acc, to_acc, amount)
    logs: List[str] = []
    if ok:
        logs.append(f"[Transfer] {msg} ({from_acc} -> {to_acc}: {amount:.2f})")
        message = f"TRANSFER:{from_acc}->{to_acc}:{amount:.2f}:{int(time.time())}"
        _, _, sec_logs = secure_exchange(message, eve, eve_prob)
        logs.extend(["[Transfer Secure Exchange]"] + sec_logs)
        status = f"{msg} ({from_acc} -> {to_acc}: {amount:.2f})"
    else:
        logs.append(f"[Transfer] Error: {msg}")
        status = msg
    return jsonify({"ok": ok, "status": status, "logs": logs})


if __name__ == "__main__":
    random.seed()
    app.run(debug=True)
