"""Checks that files parse and that links between the documents work.   python3 .github/scripts/check_repo.py"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
files = [ROOT / f for f in subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True,
                                          check=True).stdout.split("\0") if f]
problems, counts = [], {}


def anchors(path):
    """Heading names as GitHub writes them in a link."""
    heads = re.findall(r"^#+ (.+)$", path.read_text(encoding="utf-8"), re.M)
    return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in heads}


def links(path):
    for target in re.findall(r"\]\(([^)\s]+)\)", path.read_text(encoding="utf-8")):
        if target.startswith(("http:", "https:", "mailto:")):
            continue
        name, _, anchor = target.partition("#")
        where = (path.parent / name).resolve() if name else path
        if not where.exists():
            raise ValueError(f"broken link {target}")
        if anchor and anchor not in anchors(where):
            raise ValueError(f"no heading for {target}")


def shell(path):
    r = subprocess.run(["bash", "-n", str(path)], capture_output=True, text=True)
    if r.returncode:
        raise ValueError(r.stderr.strip())


CHECKS = {".py": lambda p: ast.parse(p.read_text(encoding="utf-8")), ".sh": shell, ".md": links,
          ".json": lambda p: json.loads(p.read_text(encoding="utf-8"))}
for f in files:
    check = CHECKS.get(f.suffix)
    if not check:
        continue
    counts[f.suffix] = counts.get(f.suffix, 0) + 1
    try:
        check(f)
    except (ValueError, SyntaxError) as e:
        problems.append(f"{f.relative_to(ROOT)}: {e}")
print("Checked", ", ".join(f"{n} {s}" for s, n in sorted(counts.items())))
print("\n".join(problems) or "No problems found")
sys.exit(bool(problems))
