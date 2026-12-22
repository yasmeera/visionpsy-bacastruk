# BacaStruk — local receipt & medicine-label reader (VisionPsy2)

**Track: 01 · Everyday apps** — VisionPsy Hackathon (Tether QVAC × DoraHacks).

Millions of Indonesians keep paper receipts and medicine labels they can
barely read: tiny thermal print, faded ink, dosage instructions in small type.
BacaStruk turns a phone photo into clean structured text — **100% locally**
with QVAC **VisionPsy2-850M**, so photos of purchases and medication never
leave the device. No cloud, no API key, no account.

The model reads; **the app verifies**. For receipts it re-adds the items and
checks total/cash/change arithmetic, flagging mismatches instead of trusting
the model blindly. For medicine labels it extracts name, strength, dosage and
expiry — and always shows a verify-before-use warning, because we observed
the model drop/flip "sesudah makan" (after meals) into "sebelum makan"
(before meals). See [RESULTS.md](RESULTS.md).

## Quick start

Requirements: Linux x86-64, Python 3.10+ (stdlib only), ~1 GB disk, ~2 GB free RAM.

```bash
./setup.sh            # downloads pinned llama.cpp + official VisionPsy2-850M GGUF (~580 MB)
python3 bacastruk.py receipt examples/receipt.png
python3 bacastruk.py label   examples/medicine-label.png
python3 bacastruk.py receipt examples/receipt-blurry.png
python3 bacastruk.py ask examples/receipt.png "What is the most expensive item?"
python3 web.py        # local web UI at http://127.0.0.1:8765
python3 -m unittest -v   # parser/verifier tests, no model needed
```

Example output:

```
Store : TOKO BERKAH
Date  : 23-12-2026
Items :
  - Beras 5kg: Rp68.000
  - Minyak goreng 2L: Rp42.000
  - Gula pasir 1kg: Rp17.500
  - Telur 10 butir: Rp28.000
TOTAL : Rp155.500
Cash  : Rp200.000
Change: Rp44.500

Verification:
  ✓ items sum 155,500 vs printed total 155,500
  ✓ cash 200,000 - total 155,500 = 44,500 vs printed change 44,500
```

## How it works

| Piece | What it does |
|---|---|
| VisionPsy2-850M (q4_k_m GGUF + mmproj q8) | Reads the photo, answers a strict JSON prompt |
| llama.cpp `llama-mtmd-cli` b13638 | Local inference runtime, CPU only |
| `bacastruk.py` | Prompting, tolerant JSON parsing (repairs dropped braces), Indonesian number parsing, arithmetic verification, reporting |
| `web.py` | Stdlib-only local web UI for phone-style upload |
| `setup.sh` | One-command reproducible setup with pinned versions |

Model setup: `qvac/VisionPsy2-850M-GGUF` → `VisionPsy2-850M-q4_k_m-imat.gguf`
+ `mmproj-VisionPsy2-850M-q8.gguf`, `--temp 0`, image before question,
JSON-only prompt with `null` allowed for unreadable values (exact prompts in
`bacastruk.py`). Device used for results: 4-core Linux VM, ~8 GB RAM, no GPU;
22–39 s per photo including model load.

## What was built vs reused

Reused: VisionPsy2 model + llama.cpp runtime (downloaded by `setup.sh`, not vendored).
Built for this hackathon: the BacaStruk app (CLI + web UI), verification layer,
Indonesian receipt/label prompts, synthetic test images, tests and RESULTS.md.
Prototype built 23 Dec 2026 (early start is allowed); meaningful improvements
planned for the 11–17 Jan 2027 window: real-photo test set, server mode to
avoid reloading the model per photo, and a second-pass dosage check.

## Safety

Reading aid only — not medical advice. Always compare dosage with the printed
label. Example images are synthetic; no personal data anywhere in this repo.
