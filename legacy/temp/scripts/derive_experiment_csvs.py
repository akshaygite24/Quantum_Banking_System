#!/usr/bin/env python3
"""
Derive qber_vs_eve.csv and success_vs_eve.csv from JSON logs under
  data/experiments/results/logs/prob_*/raw_*.json

Definitions:
- QBER per probability: weighted average over all records using sifted_bits as weights.
- Success rate per probability: fraction of successful logins only (otp_success == True and operation == 'login').
  Rationale: transactions may be blocked by policy when QKD fails; login success reflects authentication viability.

Outputs:
  data/experiments/qber_vs_eve.csv           (eve_probability,qber)
  data/experiments/success_vs_eve.csv        (eve_probability,success_rate)

No external dependencies required.
"""
import os
import json
import re
from glob import glob
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(__file__))
LOGS_DIR = os.path.join(ROOT, 'data', 'experiments', 'results', 'logs')
OUT_QBER = os.path.join(ROOT, 'data', 'experiments', 'qber_vs_eve.csv')
OUT_SUCC = os.path.join(ROOT, 'data', 'experiments', 'success_vs_eve.csv')

PROB_RE = re.compile(r'^prob_(?P<p>0(?:_no_eve)?|0\.\d+|1\.0)$')


def parse_prob_from_folder(folder_name: str) -> float:
    m = PROB_RE.match(folder_name)
    if not m:
        raise ValueError(f'Unrecognized folder name: {folder_name}')
    p = m.group('p')
    if p == '0_no_eve':
        return 0.0
    return float(p)


def collect_json_files() -> dict:
    if not os.path.isdir(LOGS_DIR):
        raise FileNotFoundError(f'Missing logs dir: {LOGS_DIR}')
    result = {}
    for name in os.listdir(LOGS_DIR):
        full = os.path.join(LOGS_DIR, name)
        if not os.path.isdir(full):
            continue
        try:
            prob = parse_prob_from_folder(name)
        except ValueError:
            continue
        files = glob(os.path.join(full, 'raw_*.json'))
        if files:
            result[prob] = files
    return dict(sorted(result.items()))


def aggregate(files: list) -> tuple:
    total_sifted = 0.0
    qber_weighted_sum = 0.0
    login_total = 0
    login_success = 0
    for f in files:
        with open(f, 'r', encoding='utf-8') as fh:
            data = json.load(fh)
        for rec in data:
            sifted = float(rec.get('sifted_bits', 0) or 0)
            qber = float(rec.get('qber_weighted', 0) or 0)
            total_sifted += sifted
            qber_weighted_sum += qber * sifted
            if rec.get('operation') == 'login':
                login_total += 1
                if rec.get('otp_success') is True:
                    login_success += 1
    qber_avg = (qber_weighted_sum / total_sifted) if total_sifted > 0 else 0.0
    success_rate = (login_success / login_total) if login_total > 0 else 0.0
    return qber_avg, success_rate


def main():
    mapping = collect_json_files()
    if not mapping:
        raise SystemExit('No raw_*.json files found under results/logs/')

    qber_rows = [('eve_probability', 'qber')]
    succ_rows = [('eve_probability', 'success_rate')]

    for prob, files in mapping.items():
        qber, succ = aggregate(files)
        qber_rows.append((f'{prob}', f'{qber:.6f}'))
        succ_rows.append((f'{prob}', f'{succ:.6f}'))

    os.makedirs(os.path.dirname(OUT_QBER), exist_ok=True)
    with open(OUT_QBER, 'w', encoding='utf-8') as f:
        f.write('\n'.join([','.join(r) for r in qber_rows]) + '\n')
    with open(OUT_SUCC, 'w', encoding='utf-8') as f:
        f.write('\n'.join([','.join(r) for r in succ_rows]) + '\n')

    print(f'[ok] Wrote {OUT_QBER}')
    print(f'[ok] Wrote {OUT_SUCC}')


if __name__ == '__main__':
    main()
