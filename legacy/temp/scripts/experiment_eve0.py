#!/usr/bin/env python3
"""
Experiment runner: Eve OFF (eve=False, eve_prob=0)
- Runs 10 times each: login, balance, transfer
- Parses BB84 logs from responses to compute metrics per run
- Writes raw JSON and summary Markdown under docs/results/

Prereq: start the Flask app first (python run.py)
Usage: python scripts/experiment_eve0.py [--base http://127.0.0.1:5000]
"""
import argparse
import json
import os
import re
import time
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Tuple

import requests

BASE_DEFAULT = "http://127.0.0.1:5000"
USERNAME = "alice"
PASSWORD = "password123"
RUNS = 10

BB84_ROUND_RE = re.compile(r"Round\s+(?P<round>\d+):\s+qubits=(?P<qubits>\d+),\s+kept=(?P<kept>\d+).*QBER=(?P<qber>\d+(?:\.\d+)?)%")
DECRYPT_RE = re.compile(r"^Decrypted: (?P<text>.*)$")
SECURITY_RE = re.compile(r"^\[Security\]")

@dataclass
class RunMetrics:
    operation: str
    run_index: int
    qubits_generated: int
    sifted_bits: int
    qber_weighted: float
    rounds: int
    otp_success: bool
    policy_action: str  # NONE or message
    ok: bool
    retries: int
    notes: str = ""


def parse_bb84_metrics(logs: List[str], expected_decrypted: str) -> Tuple[int, int, float, int, bool, str, int]:
    total_qubits = 0
    total_kept = 0
    qber_weighted_num = 0.0
    rounds = 0
    otp_success = False
    policy_action = "NONE"
    retries = 0

    for line in logs:
        m = BB84_ROUND_RE.search(line)
        if m:
            rounds += 1
            q = int(m.group("qubits"))
            k = int(m.group("kept"))
            qber_pct = float(m.group("qber"))  # percent, e.g. 2.00
            total_qubits += q
            total_kept += k
            # weighted by kept bits (if none kept, weight by qubits)
            weight = k if k > 0 else q
            qber_weighted_num += (qber_pct / 100.0) * weight
            continue
        if SECURITY_RE.search(line):
            policy_action = line
        if line.startswith("[Transfer Secure Exchange Retry") or line.startswith("[Login Secure Exchange Retry"):
            retries += 1
        dm = DECRYPT_RE.search(line)
        if dm:
            otp_success = (dm.group("text") == expected_decrypted)

    denom = total_kept if total_kept > 0 else (total_qubits if total_qubits > 0 else 1)
    qber_weighted = qber_weighted_num / denom
    return total_qubits, total_kept, qber_weighted, rounds, otp_success, policy_action, retries


def ensure_results_dir() -> str:
    out_dir = os.path.join("docs", "results")
    os.makedirs(out_dir, exist_ok=True)
    return out_dir


def do_login(s: requests.Session, base: str, eve: bool, eve_prob: float) -> Dict[str, Any]:
    r = s.post(f"{base}/login", json={
        "user": USERNAME,
        "pass": PASSWORD,
        "eve": eve,
        "eve_prob": eve_prob,
    })
    r.raise_for_status()
    return r.json()


def do_balance(s: requests.Session, base: str, account: str | None, eve: bool, eve_prob: float) -> Dict[str, Any]:
    payload = {
        "account": account or "",
        "eve": eve,
        "eve_prob": eve_prob,
    }
    r = s.post(f"{base}/balance", json=payload)
    r.raise_for_status()
    return r.json()


def do_transfer(s: requests.Session, base: str, from_acc: str, to_acc: str, amount: float, eve: bool, eve_prob: float) -> Dict[str, Any]:
    payload = {
        "from_acc": from_acc,
        "to_acc": to_acc,
        "amount": amount,
        "eve": eve,
        "eve_prob": eve_prob,
    }
    r = s.post(f"{base}/transfer", json=payload)
    r.raise_for_status()
    return r.json()


def get_default_accounts(s: requests.Session, base: str) -> Tuple[str, str]:
    # Source: first of user's accounts
    r = s.get(f"{base}/me/accounts")
    r.raise_for_status()
    ja = r.json()
    src = ja.get("default")
    # Destination: first payee
    r2 = s.get(f"{base}/me/payees")
    r2.raise_for_status()
    payees = r2.json().get("payees", [])
    if not payees:
        raise RuntimeError("No payees available to receive a transfer.")
    dst = payees[0]["account_no"]
    return src, dst


def summarize(results: List[RunMetrics]) -> Dict[str, Any]:
    by_op: Dict[str, List[RunMetrics]] = {}
    for rm in results:
        by_op.setdefault(rm.operation, []).append(rm)

    summary: Dict[str, Any] = {}
    for op, rows in by_op.items():
        n = len(rows)
        ok_rate = sum(1 for r in rows if r.ok) / max(1, n)
        tx_ok_rate = ok_rate
        q_avg = sum(r.qubits_generated for r in rows) / max(1, n)
        kept_avg = sum(r.sifted_bits for r in rows) / max(1, n)
        qber_avg = sum(r.qber_weighted for r in rows) / max(1, n)
        retries_avg = sum(r.retries for r in rows) / max(1, n)
        otp_rate = sum(1 for r in rows if r.otp_success) / max(1, n)
        policy_hits = sum(1 for r in rows if r.policy_action != "NONE")
        summary[op] = {
            "runs": n,
            "ok_rate": tx_ok_rate,
            "avg_qubits": q_avg,
            "avg_sifted_bits": kept_avg,
            "avg_qber": qber_avg,
            "avg_retries": retries_avg,
            "otp_success_rate": otp_rate,
            "policy_action_count": policy_hits,
        }
    return summary


def get_prob_dir(eve: bool, eve_prob: float) -> str:
    """Return directory path bucketed by Eve settings.
    - Eve OFF or prob=0 -> docs/results/logs/prob_0_no_eve
    - Eve ON -> docs/results/logs/prob_<prob>
    """
    base = os.path.join("docs", "results", "logs")
    if not eve or eve_prob == 0.0:
        return os.path.join(base, "prob_0_no_eve")
    prob_str = f"{eve_prob}"
    return os.path.join(base, f"prob_{prob_str}")


def write_outputs(raw: List[RunMetrics], summary: Dict[str, Any], ts: str, eve: bool, eve_prob: float) -> None:
    # Store summary and raw JSON in the probability folder
    out_dir = get_prob_dir(eve, eve_prob)
    os.makedirs(out_dir, exist_ok=True)
    raw_path = os.path.join(out_dir, f"raw_{ts}.json")
    sum_path = os.path.join(out_dir, f"summary_{ts}.md")

    with open(raw_path, "w", encoding="utf-8") as f:
        json.dump([asdict(r) for r in raw], f, indent=2)

    def fmt_pct(x: float) -> str:
        return f"{x*100:.2f}%"

    label = f"Eve={'ON' if eve else 'OFF'} (eve_prob={eve_prob})"
    lines = [f"# Results Summary - {label}", ""]
    for op, s in summary.items():
        lines.append(f"## {op}")
        lines.append(f"- **runs**: {s['runs']}")
        lines.append(f"- **ok_rate**: {fmt_pct(s['ok_rate'])}")
        lines.append(f"- **avg_qubits**: {s['avg_qubits']:.2f}")
        lines.append(f"- **avg_sifted_bits**: {s['avg_sifted_bits']:.2f}")
        lines.append(f"- **avg_qber**: {fmt_pct(s['avg_qber'])}")
        lines.append(f"- **avg_retries**: {s['avg_retries']:.2f}")
        lines.append(f"- **otp_success_rate**: {fmt_pct(s['otp_success_rate'])}")
        lines.append(f"- **policy_action_count**: {s['policy_action_count']}")
        lines.append("")

    with open(sum_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Wrote raw results: {raw_path}")
    print(f"Wrote summary: {sum_path}")


def ensure_combined_log_paths(eve: bool, eve_prob: float) -> Dict[str, str]:
    """Ensure combined log files exist and return paths for each operation."""
    prob_dir = get_prob_dir(eve, eve_prob)
    os.makedirs(prob_dir, exist_ok=True)
    paths = {
        "login": os.path.join(prob_dir, "login.log"),
        "balance": os.path.join(prob_dir, "balance.log"),
        "transfer": os.path.join(prob_dir, "transfer.log"),
    }
    # Touch files if not present
    for p in paths.values():
        if not os.path.exists(p):
            open(p, "a", encoding="utf-8").close()
    return paths


def append_logs(path: str, operation: str, run_index: int, logs: List[str]) -> None:
    ts_h = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"\n--- {operation} run {run_index:02d} @ {ts_h} ---\n")
        for line in logs:
            f.write(line.rstrip("\n") + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE_DEFAULT, help="Base URL of running app")
    ap.add_argument("--runs", type=int, default=RUNS)
    ap.add_argument("--amount", type=float, default=1.0)
    ap.add_argument("--eve", action="store_true", help="Enable Eve (interception simulation)")
    ap.add_argument("--eve-prob", type=float, default=0.0, help="Eve intercept probability (0.0-1.0)")
    args = ap.parse_args()

    s = requests.Session()

    results: List[RunMetrics] = []

    # Timestamp for this batch and combined log paths (bucketed by Eve settings)
    ts = time.strftime("%Y%m%d_%H%M%S")
    log_paths = ensure_combined_log_paths(args.eve, args.eve_prob)

    # Login baseline run (establish session)
    print("Logging in to establish session...")
    j = do_login(s, args.base, eve=args.eve, eve_prob=args.eve_prob)
    if not j.get("ok"):
        # Ensure we still log the failed attempt and produce a minimal summary/raw
        logs0 = j.get("logs", [])
        append_logs(log_paths["login"], "login", 1, logs0)
        tq, tk, qber_w, rounds, otp_ok, policy, retries = parse_bb84_metrics(logs0, expected_decrypted="")
        results.append(RunMetrics("login", 1, tq, tk, qber_w, rounds, otp_ok, policy, False, retries, notes="baseline login failed"))
        summary = summarize(results)
        write_outputs(results, summary, ts=ts, eve=args.eve, eve_prob=args.eve_prob)
        print("Baseline login failed; wrote logs and summary. Exiting.")
        return

    # Fetch default accounts
    from_acc, to_acc = get_default_accounts(s, args.base)
    print(f"Using from_acc={from_acc}, to_acc={to_acc}")

    # 10 runs per operation
    for i in range(1, args.runs + 1):
        # LOGIN
        j = do_login(s, args.base, eve=args.eve, eve_prob=args.eve_prob)
        logs = j.get("logs", [])
        tq, tk, qber_w, rounds, otp_ok, policy, retries = parse_bb84_metrics(logs, expected_decrypted=f"LOGIN:{USERNAME}:{int(time.time())}"[:10])
        # Note: exact timestamp match not possible; OTP success inferred by presence of any Decrypted line
        otp_ok = any(l.startswith("Decrypted:") for l in logs)
        append_logs(log_paths["login"], "login", i, logs)
        results.append(RunMetrics("login", i, tq, tk, qber_w, rounds, otp_ok, policy, bool(j.get("ok", False)), retries))

        # BALANCE
        j = do_balance(s, args.base, from_acc, eve=args.eve, eve_prob=args.eve_prob)
        logs = j.get("logs", [])
        tq, tk, qber_w, rounds, otp_ok, policy, retries = parse_bb84_metrics(logs, expected_decrypted="")
        append_logs(log_paths["balance"], "balance", i, logs)
        results.append(RunMetrics("balance", i, tq, tk, qber_w, rounds, otp_ok, policy, bool(j.get("ok", False)), retries))

        # TRANSFER
        j = do_transfer(s, args.base, from_acc, to_acc, args.amount, eve=args.eve, eve_prob=args.eve_prob)
        logs = j.get("logs", [])
        tq, tk, qber_w, rounds, otp_ok, policy, retries = parse_bb84_metrics(logs, expected_decrypted="")
        append_logs(log_paths["transfer"], "transfer", i, logs)
        results.append(RunMetrics("transfer", i, tq, tk, qber_w, rounds, otp_ok, policy, bool(j.get("ok", False)), retries))

    # Summarize and write
    summary = summarize(results)
    write_outputs(results, summary, ts=ts, eve=args.eve, eve_prob=args.eve_prob)

    print("Done.")


if __name__ == "__main__":
    main()
