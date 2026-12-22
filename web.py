#!/usr/bin/env python3
"""BacaStruk local web UI (stdlib only). Run: python3 web.py  -> http://127.0.0.1:8765
Upload a receipt or medicine-label photo; VisionPsy2 reads it locally,
BacaStruk verifies the arithmetic and shows the result. Nothing leaves the device.
"""
import base64, json, tempfile
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from bacastruk import PROMPTS, extract_json, report_label, report_receipt, run_model, verify_receipt

PAGE = """<!doctype html><meta charset=utf-8><title>BacaStruk</title>
<style>body{font-family:system-ui;max-width:640px;margin:2rem auto;padding:0 1rem}
pre{background:#111;color:#eee;padding:1rem;border-radius:8px;white-space:pre-wrap}
button{padding:.6rem 1.2rem;font-size:1rem}select,input{font-size:1rem;margin:.4rem 0}</style>
<h1>🧾 BacaStruk</h1>
<p>Read a receipt or medicine label from a photo — 100% local with
QVAC VisionPsy2-850M. Your photo never leaves this device.</p>
<select id=mode><option value=receipt>Receipt / struk</option>
<option value=label>Medicine label / label obat</option></select><br>
<input type=file id=file accept="image/*"><br>
<button onclick=go()>Read photo</button>
<pre id=out>Result will appear here (local model, ~20-40s on CPU).</pre>
<script>
async function go(){
  const f=document.getElementById('file').files[0];
  if(!f){alert('Choose a photo first');return}
  const out=document.getElementById('out'); out.textContent='Reading locally…';
  const b64=await new Promise(r=>{const fr=new FileReader();
    fr.onload=()=>r(fr.result.split(',')[1]); fr.readAsDataURL(f)});
  const res=await fetch('/read',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({mode:document.getElementById('mode').value,image_b64:b64})});
  const j=await res.json(); out.textContent=j.report||j.error||'error';
}
</script>"""

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGE.encode()
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def do_POST(self):
        try:
            req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            mode = req["mode"] if req["mode"] in PROMPTS else "receipt"
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
                tf.write(base64.b64decode(req["image_b64"])); path = tf.name
            raw, elapsed = run_model(path, PROMPTS[mode])
            data = extract_json(raw)
            if data is None:
                out = {"error": "Model did not return parseable JSON:\n" + raw}
            else:
                rep = report_receipt(data, raw, elapsed) if mode == "receipt" else report_label(data, raw, elapsed)
                out = {"report": rep, "data": data,
                       "checks": [{"ok": ok, "message": m} for ok, m in verify_receipt(data)] if mode == "receipt" else []}
        except Exception as e:  # surface honestly in UI
            out = {"error": str(e)}
        body = json.dumps(out).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body))); self.end_headers()
        self.wfile.write(body)
    def log_message(self, *a):
        pass

if __name__ == "__main__":
    print("BacaStruk at http://127.0.0.1:8765")
    HTTPServer(("127.0.0.1", 8765), H).serve_forever()
