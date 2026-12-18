"""Compare the numbers in a rewrite with the original PDF, both ways.

  python3 check_numbers.py SITE [PDF]      PDF defaults to SITE/original.pdf; needs pdftotext
Every hit is something to look at, not proof of an error: figures, rounding and unit changes also show up.
"""
import re, subprocess, sys
from pathlib import Path
if len(sys.argv) < 2: sys.exit(__doc__)
site = Path(sys.argv[1]); pdf = sys.argv[2] if len(sys.argv) > 2 else site / "original.pdf"
src = subprocess.run(["pdftotext", "-layout", str(pdf), "-"], check=True, capture_output=True, text=True).stdout
md = (site / "paper.md").read_text()
def nums(t):
    t = re.sub(r"(?<=\d),(?=\d{3}\b)", "", t)
    return re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w]|\.\d)", t)
key = lambda n: n.rstrip("0").rstrip(".") if "." in n else n
a, b = {key(n) for n in nums(src)}, {key(n) for n in nums(md)}
def show(head, text, missing, keep):
    print(head); count = 0
    for i, line in enumerate(text.splitlines(), 1):
        if line.startswith("#"): continue
        line = re.sub(r"(?i)\b(sections?|sec\.?|table|figure|fig\.?) \d[\d.]*", "", line)
        hit = [n for n in dict.fromkeys(nums(line)) if key(n) in missing and keep(n)]
        if hit: count += 1; print(f"  line {i}: {', '.join(hit)}  |  {' '.join(line.split())[:90]}")
    print("  none" if not count else "")
show("In the rewrite, not found in the PDF (possible mistakes):", md, b - a, lambda n: len(n) > 1)
show("Decimals in the PDF, not in the rewrite (possible omissions):", src, a - b, lambda n: "." in n)
