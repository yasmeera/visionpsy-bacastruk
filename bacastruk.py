#!/usr/bin/env python3
"""BacaStruk — local receipt & medicine-label reader powered by QVAC VisionPsy2-850M.

Runs 100% locally via llama.cpp (llama-mtmd-cli) with the official
qvac/VisionPsy2-850M GGUF (q4_k_m) + mmproj. No cloud, no API key:
photos of receipts and medicine labels never leave the device.

The model reads; this app verifies. For receipts it re-adds the items
and checks total / cash / change arithmetic, flagging any mismatch
instead of trusting the model blindly. For medicine labels it extracts
name, strength, dosage and expiry and always shows a verify warning,
because small models can flip words like "sesudah" (after) into
"sebelum" (before) — observed in our own tests, see RESULTS.md.
"""
import argparse, json, os, re, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DEFAULT_BIN = ROOT / "bin" / "llama-b13638" / "llama-mtmd-cli"
DEFAULT_MODEL = ROOT / "models" / "model.gguf"
DEFAULT_MMPROJ = ROOT / "models" / "mmproj.gguf"

PROMPTS = {
    "receipt": (
        "Read this receipt photo. Reply with ONLY a JSON object, no other text:\n"
        '{"store": "...", "date": "...", "items": [{"name": "...", "price": 0}], '
        '"total": 0, "cash": 0, "change": 0}\n'
        "Prices are plain numbers without thousand separators (155500 not 155.500). "
        "If a value is covered or unreadable, use null instead of guessing."
    ),
    "label": (
        "Read this medicine label photo. Reply with ONLY a JSON object, no other text:\n"
        '{"medicine": "...", "strength": "...", "dosage": "...", '
        '"max_daily": "...", "expiry": "..."}\n'
        "Copy the dosage wording exactly as printed. "
        "If a field is unreadable, use null instead of guessing."
    ),
}

def find_binary(explicit=None):
    cands = [explicit, os.environ.get("LLAMA_MTMD_CLI"), str(DEFAULT_BIN), "llama-mtmd-cli"]
    for c in cands:
        if c and (Path(c).exists() or _which(c)):
            return c
    return None

def _which(name):
    from shutil import which
    return which(name)

def run_model(image, prompt, binary=None, model=None, mmproj=None, threads=4, max_tokens=384):
    binary = find_binary(binary)
    model = model or os.environ.get("VISIONPSY_MODEL", str(DEFAULT_MODEL))
    mmproj = mmproj or os.environ.get("VISIONPSY_MMPROJ", str(DEFAULT_MMPROJ))
    if not binary:
        raise SystemExit("llama-mtmd-cli not found. Run ./setup.sh first.")
    for p, what in [(model, "model"), (mmproj, "mmproj"), (image, "image")]:
        if not Path(p).exists():
            raise SystemExit(f"{what} not found: {p} (run ./setup.sh for model files)")
    cmd = [binary, "-m", str(model), "--mmproj", str(mmproj),
           "--image", str(image), "-p", prompt,
           "-n", str(max_tokens), "--temp", "0", "-t", str(threads)]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
    elapsed = time.time() - t0
    if proc.returncode != 0:
        raise SystemExit(f"llama-mtmd-cli failed ({proc.returncode}):\n{proc.stderr[-2000:]}")
    return proc.stdout.strip(), elapsed

def extract_json(text):
    """Pull the first JSON object out of a model reply (tolerates fences/prose)."""
    text = re.sub(r"```(?:json)?", "", text)
    start = text.find("{")
    if start < 0:
        # Small models sometimes drop the opening brace: '"a": 1, "b": 2}'
        stripped = text.strip()
        if stripped.startswith('"') and ":" in stripped:
            try:
                return json.loads("{" + stripped.rstrip(","))
            except json.JSONDecodeError:
                return None
        return None
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except json.JSONDecodeError:
                    return None
    return None

def to_number(v):
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d.,-]", "", str(v))
    if not s:
        return None
    # Indonesian format: 155.500 or 155,500 thousand separators, no decimals on receipts
    s = s.replace(".", "").replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None

def verify_receipt(data):
    """Arithmetic cross-checks. Returns list of (ok, message)."""
    checks = []
    items = data.get("items") or []
    prices = [to_number(i.get("price")) for i in items if isinstance(i, dict)]
    total, cash, change = (to_number(data.get(k)) for k in ("total", "cash", "change"))
    if prices and all(p is not None for p in prices) and total is not None:
        s = sum(prices)
        checks.append((abs(s - total) < 0.5,
                       f"items sum {s:,.0f} vs printed total {total:,.0f}"))
    elif prices and any(p is None for p in prices):
        checks.append((False, "some item prices unreadable — total cannot be verified"))
    if cash is not None and total is not None and change is not None:
        checks.append((abs((cash - total) - change) < 0.5,
                       f"cash {cash:,.0f} - total {total:,.0f} = {cash-total:,.0f} vs printed change {change:,.0f}"))
    return checks

def fmt_rp(v):
    n = to_number(v)
    return "?" if n is None else f"Rp{n:,.0f}".replace(",", ".")

def report_receipt(data, raw, elapsed):
    lines = [f"Store : {data.get('store') or '?'}", f"Date  : {data.get('date') or '?'}", "Items :"]
    for i in data.get("items") or []:
        lines.append(f"  - {i.get('name','?')}: {fmt_rp(i.get('price'))}")
    lines += [f"TOTAL : {fmt_rp(data.get('total'))}",
              f"Cash  : {fmt_rp(data.get('cash'))}",
              f"Change: {fmt_rp(data.get('change'))}", "", "Verification:"]
    checks = verify_receipt(data)
    if not checks:
        lines.append("  ⚠ not enough readable numbers to verify — check the photo yourself")
    for ok, msg in checks:
        lines.append(f"  {'✓' if ok else '✗ MISMATCH'} {msg}")
    if checks and not all(ok for ok, _ in checks):
        lines.append("  ⚠ The model may have misread a digit. Compare with the photo before trusting this.")
    lines.append(f"\n(model: VisionPsy2-850M q4_k_m local, {elapsed:.0f}s)")
    return "\n".join(lines)

def report_label(data, raw, elapsed):
    lines = [f"Medicine : {data.get('medicine') or '?'} {data.get('strength') or ''}".rstrip(),
             f"Dosage   : {data.get('dosage') or '?'}",
             f"Max/day  : {data.get('max_daily') or '?'}",
             f"Expiry   : {data.get('expiry') or '?'}", "",
             "⚠ VERIFY BEFORE USE: small vision models can flip dosage words",
             "  (e.g. 'sesudah makan' = after meals vs 'sebelum makan' = before meals).",
             "  Always compare with the printed label. This is a reading aid, not medical advice.",
             f"\n(model: VisionPsy2-850M q4_k_m local, {elapsed:.0f}s)"]
    return "\n".join(lines)

def main(argv=None):
    ap = argparse.ArgumentParser(description="BacaStruk — local VisionPsy2 receipt/label reader")
    ap.add_argument("mode", choices=["receipt", "label", "ask"])
    ap.add_argument("image")
    ap.add_argument("question", nargs="?", help="for ask mode")
    ap.add_argument("--json", action="store_true", help="print parsed JSON + checks")
    ap.add_argument("--raw", action="store_true", help="also print raw model reply")
    ap.add_argument("--threads", type=int, default=4)
    args = ap.parse_args(argv)

    prompt = args.question if args.mode == "ask" else PROMPTS[args.mode]
    if args.mode == "ask" and not prompt:
        ap.error("ask mode needs a question")
    raw, elapsed = run_model(args.image, prompt, threads=args.threads)
    if args.mode == "ask":
        print(raw)
        print(f"\n(model: VisionPsy2-850M q4_k_m local, {elapsed:.0f}s)")
        return 0
    data = extract_json(raw)
    if data is None:
        print("Model did not return parseable JSON. Raw reply:\n" + raw)
        return 1
    if args.json:
        out = {"data": data, "seconds": round(elapsed, 1)}
        if args.mode == "receipt":
            out["checks"] = [{"ok": ok, "message": m} for ok, m in verify_receipt(data)]
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        print(report_receipt(data, raw, elapsed) if args.mode == "receipt"
              else report_label(data, raw, elapsed))
    if args.raw:
        print("\n--- raw model reply ---\n" + raw)
    return 0

if __name__ == "__main__":
    sys.exit(main())
