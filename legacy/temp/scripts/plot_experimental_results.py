#!/usr/bin/env python3
"""
Generate experimental results figures for the paper.

Inputs (CSV in data/experiments/):
  - qber_vs_eve.csv: columns -> eve_probability,qber
  - success_vs_eve.csv: columns -> eve_probability,success_rate

Outputs (SVG in docs/diagrams/svg/):
  - figure_5_qber_vs_eve.svg
  - figure_5_success_vs_eve.svg

Usage:
  python scripts/plot_experimental_results.py

Dependencies:
  - matplotlib (pip install matplotlib)
"""
import os
import csv
from typing import List, Tuple
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(__file__))
DATA_DIR = os.path.join(ROOT, 'data', 'experiments')
OUT_DIR = os.path.join(ROOT, 'docs', 'diagrams', 'img')

QBER_CSV = os.path.join(DATA_DIR, 'qber_vs_eve.csv')
SUCCESS_CSV = os.path.join(DATA_DIR, 'success_vs_eve.csv')

os.makedirs(OUT_DIR, exist_ok=True)


def read_xy_csv(path: str, x_col: str, y_col: str) -> Tuple[List[float], List[float]]:
    xs, ys = [], []
    with open(path, 'r', newline='') as f:
        reader = csv.DictReader(f)
        if x_col not in reader.fieldnames or y_col not in reader.fieldnames:
            raise ValueError(f"CSV {path} must contain columns '{x_col}' and '{y_col}'. Found: {reader.fieldnames}")
        for row in reader:
            try:
                xs.append(float(row[x_col]))
                ys.append(float(row[y_col]))
            except ValueError:
                # Skip rows with non-numeric data
                continue
    if not xs:
        raise ValueError(f"No numeric data found in {path}")
    return xs, ys


def plot_qber_vs_eve():
    if not os.path.exists(QBER_CSV):
        print(f"[skip] Missing {QBER_CSV}. Provide CSV with columns: eve_probability,qber")
        return
    x, y = read_xy_csv(QBER_CSV, 'eve_probability', 'qber')
    plt.figure(figsize=(6, 4))
    plt.plot(x, y, marker='o', linewidth=2, label='QBER')
    # Reference threshold (classic BB84 approx without decoy states ~11%)
    thresh = 0.11
    plt.axhline(thresh, color='r', linestyle='--', label=f'Threshold ~{thresh*100:.0f}%')
    plt.xlabel('Eve probability')
    plt.ylabel('QBER')
    plt.title('Figure 5a. QBER vs. Eve Probability')
    plt.grid(True, linestyle=':', linewidth=0.6)
    plt.legend()
    out_svg = os.path.join(OUT_DIR, 'figure_5_qber_vs_eve.svg')
    out_png = os.path.join(OUT_DIR, 'figure_5_qber_vs_eve.png')
    plt.tight_layout()
    plt.savefig(out_svg)
    plt.savefig(out_png, dpi=300)
    plt.close()
    print(f"[ok] Wrote {out_svg}")
    print(f"[ok] Wrote {out_png}")


def plot_success_vs_eve():
    if not os.path.exists(SUCCESS_CSV):
        print(f"[skip] Missing {SUCCESS_CSV}. Provide CSV with columns: eve_probability,success_rate")
        return
    x, y = read_xy_csv(SUCCESS_CSV, 'eve_probability', 'success_rate')
    plt.figure(figsize=(6, 4))
    plt.plot(x, y, marker='s', linewidth=2, color='#2a9d8f', label='Success rate')
    plt.xlabel('Eve probability')
    plt.ylabel('Success rate')
    plt.title('Figure 5b. Success Rate vs. Eve Probability')
    plt.ylim(-0.05, 1.05)
    plt.grid(True, linestyle=':', linewidth=0.6)
    plt.legend()
    out_svg = os.path.join(OUT_DIR, 'figure_5_success_vs_eve.svg')
    out_png = os.path.join(OUT_DIR, 'figure_5_success_vs_eve.png')
    plt.tight_layout()
    plt.savefig(out_svg)
    plt.savefig(out_png, dpi=300)
    plt.close()
    print(f"[ok] Wrote {out_svg}")
    print(f"[ok] Wrote {out_png}")


if __name__ == '__main__':
    plot_qber_vs_eve()
    plot_success_vs_eve()
