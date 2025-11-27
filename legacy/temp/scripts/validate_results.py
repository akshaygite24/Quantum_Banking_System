#!/usr/bin/env python3
"""
Validate that combined logs, raw JSON, and summary MD agree for each probability folder.
- Parses login.log, balance.log, transfer.log to recompute qubits/kept/QBER per run and averages
- Loads raw_*.json and summary_*.md and compares key metrics with a small tolerance
Usage:
  python scripts/validate_results.py
"""
import os
import re
import json
from glob import glob
from statistics import mean
from typing import Dict, List, Tuple

ROOT = os.path.join("docs", "results", "logs")
OPS = ["login", "balance", "transfer"]
ROUND_RE = re.compile(r"Round\s+(?P<round>\d+):\s+qubits=(?P<qubits>\d+),\s+kept=(?P<kept>\d+).*QBER=(?P<qber>\d+(?:\.\d+)?)%")
RUN_HDR_RE = re.compile(r"^---\s+(?P<op>\w+)\s+run\s+(?P<idx>\d+)\s+@\s+(?P<ts>.+)\s+---$")
MD_VAL_RE = re.compile(r"- \*\*(?P<key>[^*]+)\*\*: (?P<val>.+)$")

TOL = 1e-6

def parse_logs(path: str) -> List[Dict]:
    runs: Dict[int, Dict[str, List[Tuple[int,int,float]]]] = {}
    if not os.path.exists(path):
        return []
    current_idx = None
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")
            m_hdr = RUN_HDR_RE.match(line)
            if m_hdr:
                current_idx = int(m_hdr.group("idx"))
                runs.setdefault(current_idx, {"rounds": []})
                continue
            m = ROUND_RE.search(line)
            if m and current_idx is not None:
                q = int(m.group("qubits"))
                k = int(m.group("kept"))
                qber = float(m.group("qber")) / 100.0
                runs[current_idx]["rounds"].append((q, k, qber))
    out = []
    for idx in sorted(runs.keys()):
        r = runs[idx]
        rounds = r["rounds"]
        tq = sum(q for q,_,_ in rounds)
        tk = sum(k for _,k,_ in rounds)
        if rounds:
            # weighted average by kept if >0 else by qubits
            wsum = sum((k if k>0 else q) for q,k,_ in rounds) or 1
            qber_w = sum(((k if k>0 else q)*qb) for q,k,qb in rounds) / wsum
        else:
            qber_w = 0.0
        out.append({"run_index": idx, "qubits_generated": tq, "sifted_bits": tk, "qber_weighted": qber_w})
    return out


def parse_summary_md(md_path: str) -> Dict[str, Dict[str, float]]:
    result: Dict[str, Dict[str, float]] = {}
    if not os.path.exists(md_path):
        return result
    current_op = None
    with open(md_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("## "):
                current_op = line.strip().lstrip("## ")
                result[current_op] = {}
            else:
                m = MD_VAL_RE.match(line.strip())
                if m and current_op:
                    key = m.group("key").strip().rstrip(":")
                    val = m.group("val").strip()
                    # try number parse
                    if val.endswith("%") and any(x in key.lower() for x in ["rate", "qber"]):
                        try:
                            result[current_op][key] = float(val.rstrip("%")) / 100.0
                        except Exception:
                            pass
                    else:
                        try:
                            result[current_op][key] = float(val)
                        except Exception:
                            result[current_op][key] = val
    return result


def load_raw_json(raw_path: str) -> Dict[str, List[Dict]]:
    if not os.path.exists(raw_path):
        return {}
    with open(raw_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    by_op: Dict[str, List[Dict]] = {}
    for row in data:
        by_op.setdefault(row["operation"], []).append(row)
    return by_op


def compare(avg_from_logs: Dict[str, Dict[str, float]], summary: Dict[str, Dict[str, float]], raw_by_op: Dict[str, List[Dict]]):
    errs: List[str] = []
    for op in OPS:
        if op not in avg_from_logs or op not in summary:
            continue
        L = avg_from_logs[op]
        S = summary[op]
        # Compare metrics present in summary
        for key_pair in [("avg_qubits", "avg_qubits"), ("avg_sifted_bits", "avg_sifted_bits"), ("avg_qber", "avg_qber")]:
            kL, kS = key_pair
            if kS in S and kL in L:
                if abs(L[kL] - S[kS]) > 1e-2:  # allow small diff
                    errs.append(f"{op}: summary {kS}={S[kS]:.4f} vs logs {kL}={L[kL]:.4f}")
        # Compare raw averages to logs
        if op in raw_by_op and raw_by_op[op]:
            rq = mean(r.get("qubits_generated", 0) for r in raw_by_op[op])
            rk = mean(r.get("sifted_bits", 0) for r in raw_by_op[op])
            rqb = mean(r.get("qber_weighted", 0) for r in raw_by_op[op])
            if abs(L.get("avg_qubits", 0)-rq) > 1e-2:
                errs.append(f"{op}: raw avg_qubits {rq:.4f} vs logs {L.get('avg_qubits',0):.4f}")
            if abs(L.get("avg_sifted_bits", 0)-rk) > 1e-2:
                errs.append(f"{op}: raw avg_sifted_bits {rk:.4f} vs logs {L.get('avg_sifted_bits',0):.4f}")
            if abs(L.get("avg_qber", 0)-rqb) > 1e-4:
                errs.append(f"{op}: raw avg_qber {rqb:.6f} vs logs {L.get('avg_qber',0):.6f}")
    return errs


def main():
    prob_dirs = sorted([d for d in glob(os.path.join(ROOT, "*")) if os.path.isdir(d)])
    any_err = False
    for prob_dir in prob_dirs:
        label = os.path.basename(prob_dir)
        # Combined logs -> recompute averages
        avg_from_logs: Dict[str, Dict[str, float]] = {}
        for op in OPS:
            entries = parse_logs(os.path.join(prob_dir, f"{op}.log"))
            if entries:
                avg_from_logs[op] = {
                    "avg_qubits": mean(e["qubits_generated"] for e in entries),
                    "avg_sifted_bits": mean(e["sifted_bits"] for e in entries),
                    "avg_qber": mean(e["qber_weighted"] for e in entries),
                }
            else:
                avg_from_logs[op] = {"avg_qubits": 0.0, "avg_sifted_bits": 0.0, "avg_qber": 0.0}
        # Latest summary/raw in folder
        md_files = sorted(glob(os.path.join(prob_dir, "summary_*.md")))
        raw_files = sorted(glob(os.path.join(prob_dir, "raw_*.json")))
        if not md_files or not raw_files:
            print(f"[WARN] Missing summary/raw in {label}")
            continue
        md_path = md_files[-1]
        raw_path = raw_files[-1]
        summary = parse_summary_md(md_path)
        raw_by_op = load_raw_json(raw_path)
        errs = compare(avg_from_logs, summary, raw_by_op)
        if errs:
            any_err = True
            print(f"[MISMATCH] {label}")
            for e in errs:
                print("  -", e)
        else:
            print(f"[OK] {label} matches across logs/raw/summary")
    if any_err:
        exit(1)

if __name__ == "__main__":
    main()
