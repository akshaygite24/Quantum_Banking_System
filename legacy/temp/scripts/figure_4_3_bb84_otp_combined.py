import sys
import time
import subprocess
import shutil
from pathlib import Path
import requests


def render_with_kroki(code: str, out_path: Path, fmt: str, retries: int = 4, timeout: int = 20) -> bool:
    url = f"https://kroki.io/mermaid/{fmt}"
    backoff = 1.5
    for attempt in range(1, retries + 1):
        try:
            r = requests.post(url, data=code.encode("utf-8"), timeout=timeout)
            if r.status_code >= 400:
                raise requests.HTTPError(f"HTTP {r.status_code} for {url}", response=r)
            out_path.write_bytes(r.content)
            return True
        except Exception:
            if attempt == retries:
                return False
            time.sleep(backoff ** attempt)
    return False


def render_with_mmdc(src: Path, out_path: Path, fmt: str) -> bool:
    mmdc = shutil.which("mmdc")
    if not mmdc:
        return False
    args = [mmdc, "-i", str(src), "-o", str(out_path), "-t", "neutral", "--backgroundColor", "#ffffff"]
    if fmt.lower() == "svg":
        args += ["--width", "1200"]
    else:
        args += ["--scale", "2"]
    try:
        subprocess.run(args, check=True)
        return True
    except Exception:
        return False


project = r"d:\College\B. Tech\Sem 1\Major Project\Quantum_Banking_System"
src = Path(project) / r"docs\diagrams\src\figure_4_3_bb84_otp_combined.mmd"
img = Path(project) / r"docs\diagrams\img"
img.mkdir(parents=True, exist_ok=True)
code = src.read_text(encoding="utf-8")

for fmt in ("svg", "png"):
    out = img / f"figure_4_3_bb84_otp_combined.{fmt}"
    if render_with_kroki(code, out, fmt):
        continue
    if render_with_mmdc(src, out, fmt):
        continue
    print(
        (
            f"Failed to render {fmt}. You can install Mermaid CLI and retry:\n"
            f"  npm install -g @mermaid-js/mermaid-cli\n"
            f"Then rerun this script."
        ),
        file=sys.stderr,
    )
    sys.exit(1)
