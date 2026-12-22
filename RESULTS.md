# RESULTS — BacaStruk (Everyday apps track)

Device: Linux VM, 4 CPU cores, ~8 GB RAM, no GPU.
Model: `qvac/VisionPsy2-850M-GGUF` q4_k_m-imat (464 MB) + mmproj q8 (114 MB),
run locally with llama.cpp `llama-mtmd-cli` b13638, `--temp 0`, 4 threads.
All example images are synthetic (generated for this project, no personal data)
and live in `examples/`. Reproduce with `./setup.sh` then the commands below.
Timings include model load on every call (CLI mode).

## Example 1 — clear receipt (`examples/receipt.png`)

Expected: Beras 5kg 68.000; Minyak goreng 2L 42.000; Gula pasir 1kg 17.500;
Telur 10 butir 28.000; TOTAL 155.500; cash 200.000; change 44.500.

Command: `python3 bacastruk.py receipt examples/receipt.png --raw` (39 s)

Original model answer:
```json
{"store": "TOKO BERKAH", "date": "23-12-2026", "items": [{"name": "Beras 5kg", "price": 68000}, {"name": "Minyak goreng 2L", "price": 42000}, {"name": "Gula pasir 1kg", "price": 17500}, {"name": "Telur 10 butir", "price": 28000}], "total": 155500, "cash": 200000, "change": 44500}
```
Final result: all fields correct. Verification ✓ items sum = total,
✓ cash − total = change. No corrections needed.

## Example 2 — medicine label (`examples/medicine-label.png`)

Expected: PARACETAMOL 500 mg; dosage "1 tablet, 3x sehari **sesudah makan**"
(after meals); max 4 gram/day; expiry 08-2027.

Command: `python3 bacastruk.py label examples/medicine-label.png --raw` (22 s)

Original model answer (note the dropped opening brace — repaired by the parser):
```
"medicine": "PARACETAMOL", "strength": "500 mg", "dosage": "1 tablet, 3x sehari", "max_daily": "4 gram/hari", "expiry": "08-2027"}
```
Final result: name, strength, max dose and expiry correct, **but the dosage
dropped "sesudah makan" (after meals)**. In a separate free-form run the model
went further and flipped it to "**sebelum** makan" (before meals) — the exact
opposite instruction. Correction applied by design: BacaStruk never presents
dosage as authoritative; every label result carries a verify-before-use warning
naming this failure mode. This is the difficult case we would like Research to
improve: small-print qualifier words ("sesudah/sebelum", before/after) on
Indonesian medicine labels are dropped or flipped even when the rest is perfect.

## Example 3 — blurry, tilted receipt (`examples/receipt-blurry.png`)

Same receipt as Example 1, rotated 4° and Gaussian-blurred (radius 3.2).

Command: `python3 bacastruk.py receipt examples/receipt-blurry.png --raw` (39 s)

Original model answer:
```json
{"store": "TOKO BERKAH", "date": "23-12-2026", "items": [{"name": "Beras 5kg", "price": 68000}, {"name": "Minyak goreng", "price": 42000}, {"name": "Gula pasir 1kg", "price": 17500}, {"name": "Telur 10 butir", "price": 28000}], "total": 155500, "cash": 200000, "change": 44500}
```
Final result: every number correct despite blur/tilt (only "2L" dropped from an
item name). Verification ✓ both checks. No corrections needed.

## Extra probe — damaged receipt (`examples/receipt-damaged.png`)

Receipt with a grey stain box over part of the totals area, blurred and tilted.
Free-form prompt asking it to write UNREADABLE for covered values: the model
still produced every number, including ones under/near the stain — it guesses
rather than admitting unreadability. That is why BacaStruk verifies arithmetic
and warns on mismatch instead of trusting the read, and why the JSON prompt
explicitly allows `null` for unreadable values.

## What might still go wrong

- Real phone photos: glare, shadows, crumpled thermal paper, handwriting.
- Dosage qualifiers dropped/flipped (Example 2) — mitigated by warnings, not solved.
- Confident guessing on covered digits — mitigated by arithmetic checks; a
  misread that still sums correctly would pass, so the photo stays the source of truth.
- Speed: 22–39 s per photo on this 4-core CPU VM (includes model load each call).
