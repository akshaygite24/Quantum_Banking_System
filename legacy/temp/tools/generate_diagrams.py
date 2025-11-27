import os
import shutil
import subprocess
from dataclasses import dataclass
from typing import Dict, List, Tuple
import sqlite3

# Optional: ERD generation using eralchemy2 if installed
try:
    from eralchemy2 import render_er
except Exception:
    render_er = None

try:
    from jinja2 import Template
except Exception:
    Template = None

ROOT = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(ROOT, os.pardir))  # project root
DIAGRAMS = os.path.join(ROOT, 'docs', 'diagrams')
SVG_OUT = os.path.join(DIAGRAMS, 'svg')
TEMPLATES = os.path.join(ROOT, 'templates')
os.makedirs(DIAGRAMS, exist_ok=True)
os.makedirs(SVG_OUT, exist_ok=True)


@dataclass
class Ctx:
    routes: str = 'app/routes.py'
    crypto: str = 'app/services/crypto.py'
    models: str = 'app/models.py'
    config: str = 'app/config.py'
    db: str = 'bank.db'
    threshold: float = 0.11
    max_rounds: int = 50


def render_template(src: str, dst: str, ctx: Ctx):
    if Template is None:
        raise RuntimeError('jinja2 is required: pip install jinja2')
    with open(src, 'r', encoding='utf-8') as f:
        t = Template(f.read())
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(t.render(**ctx.__dict__))


def mmdc(infile: str, outfile: str):
    """Render a Mermaid file to an image.

    Prefers a locally available 'mmdc' on PATH. If not found, falls back to using
    npx to execute the Mermaid CLI without requiring a global install.
    """
    mmdc_path = shutil.which('mmdc')
    if mmdc_path:
        cmd = [mmdc_path, '-i', infile, '-o', outfile, '-b', 'transparent', '-s', '1.25']
    else:
        cmd = ['npx', '-y', '@mermaid-js/mermaid-cli', 'mmdc', '-i', infile, '-o', outfile, '-b', 'transparent', '-s', '1.25']
    try:
        subprocess.run(cmd, check=True)
    except FileNotFoundError as e:
        raise RuntimeError(
            "Mermaid CLI not found. Install Node and either (a) install mmdc globally: "
            "'npm install -g @mermaid-js/mermaid-cli' or (b) ensure 'npx' is available."
        ) from e


def generate_mermaid(ctx: Ctx):
    pairs = [
        ('architecture.mmd.j2', 'architecture.mmd'),
        ('dfd_login.mmd.j2', 'dfd_login.mmd'),
        ('dfd_balance.mmd.j2', 'dfd_balance.mmd'),
        ('dfd_transfer.mmd.j2', 'dfd_transfer.mmd'),
        ('math_model.mmd.j2', 'math_model.mmd'),
    ]
    for src, dst in pairs:
        mmd_path = os.path.join(DIAGRAMS, dst)
        render_template(os.path.join(TEMPLATES, src), mmd_path, ctx)
        # Render to SVG and PNG in docs/diagrams/svg
        base = os.path.splitext(os.path.basename(dst))[0]
        svg_path = os.path.join(SVG_OUT, f"{base}.svg")
        png_path = os.path.join(SVG_OUT, f"{base}.png")
        mmdc(mmd_path, svg_path)
        mmdc(mmd_path, png_path)


def generate_erd(db_uri: str, out_path: str):
    if render_er is None:
        raise RuntimeError('eralchemy2 is required: pip install eralchemy2')
    render_er(db_uri, out_path)


def generate_mermaid_erd_sqlite(db_path: str, mmd_out: str, svg_out: str):
    """Generate a Mermaid ERD from a SQLite DB without graphviz/pygraphviz.

    - Discovers tables, columns, and foreign keys using sqlite3 PRAGMAs
    - Writes a Mermaid erDiagram to mmd_out and renders to svg_out
    """
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"SQLite database not found: {db_path}")

    con = sqlite3.connect(db_path)
    con.row_factory = sqlite3.Row
    cur = con.cursor()

    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;")
    tables = [r[0] for r in cur.fetchall()]

    columns: Dict[str, List[Dict[str, str]]] = {}
    fks: List[Tuple[str, str, str, str]] = []  # (from_table, from_col, to_table, to_col)

    for t in tables:
        cur.execute(f"PRAGMA table_info('{t}')")
        cols = []
        for row in cur.fetchall():
            cols.append({
                'name': row['name'],
                'type': row['type'] or 'TEXT',
                'pk': bool(row['pk'])
            })
        columns[t] = cols

        cur.execute(f"PRAGMA foreign_key_list('{t}')")
        for row in cur.fetchall():
            fks.append((t, row['from'], row['table'], row['to']))

    con.close()

    lines: List[str] = ["erDiagram"]

    # Entities
    for t in tables:
        lines.append(f"  {t} {{")
        for col in columns[t]:
            typ = (col['type'] or 'TEXT').lower()
            # Mermaid ERD wants simple types; keep as-is
            suffix = ' PK' if col['pk'] else ''
            lines.append(f"    {typ} {col['name']}{suffix}")
        lines.append("  }")

    # Relationships (parent ||--o{ child)
    # child table has FK to parent table
    for (child, child_col, parent, parent_col) in fks:
        label = f"{child_col}_to_{parent_col}"
        lines.append(f"  {parent} ||--o{{ {child} : {label}")

    mmd_text = "\n".join(lines) + "\n"
    with open(mmd_out, 'w', encoding='utf-8') as f:
        f.write(mmd_text)

    # Render to SVG and PNG
    mmdc(mmd_out, svg_out)
    png_out = os.path.splitext(svg_out)[0] + '.png'
    mmdc(mmd_out, png_out)


def main():
    ctx = Ctx()

    # Mermaid-based diagrams
    generate_mermaid(ctx)

    # ERD from SQLite using Mermaid (no graphviz/pygraphviz required)
    try:
        erd_svg = os.path.join(SVG_OUT, 'erd.svg')
        erd_mmd = os.path.join(DIAGRAMS, 'erd.mmd')
        db_path = os.path.join(ROOT, ctx.db)
        generate_mermaid_erd_sqlite(db_path, erd_mmd, erd_svg)
    except Exception as e:
        # Fallback to eralchemy2 (requires pygraphviz/graphviz)
        try:
            db_uri = f"sqlite:///{os.path.join(ROOT, ctx.db)}"
            erd_png = os.path.join(SVG_OUT, 'erd.png')
            generate_erd(db_uri, erd_png)
        except Exception as e2:
            print('Skipping ERD (Mermaid ERD reflect failed; and eralchemy2/graphviz not available):', e, '|', e2)

    print('Diagrams written to:', DIAGRAMS)


if __name__ == '__main__':
    main()
