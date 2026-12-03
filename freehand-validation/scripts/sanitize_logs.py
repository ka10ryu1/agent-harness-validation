"""Write a sanitized copy (opaque encrypted reasoning blobs and base64 image payloads removed) of a run's raw logs to logs/<run>/ (emails, bearer/JWT tokens, API-key-like strings masked).
auth.json is never in a session directory; raw/ itself stays git-ignored."""
import re, shutil, sys
from pathlib import Path

run = Path(sys.argv[1]); out = run.parents[1] / "logs" / run.name
PAT = [(re.compile(r'"encrypted_content"\s*:\s*"[^"]*"'), '"encrypted_content": "<encrypted>"'),
       (re.compile(r"data:image/([a-z]+);base64,[A-Za-z0-9+/=]{64,}"), r"data:image/\1;base64,<image omitted>"),
       (re.compile(r"[A-Za-z0-9._%+-]+@(?!example\.com)[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "<email>"),
       (re.compile(r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"), "<jwt>"),
       (re.compile(r"(?i)bearer\s+[A-Za-z0-9._-]{16,}"), "Bearer <token>"),
       (re.compile(r"\b(sk|rk|pk)-[A-Za-z0-9_-]{16,}"), "<api-key>"),
       (re.compile(r"/home/lsyp\b"), "/home/<user>"),
       # account identifiers in Codex session rollouts (session_meta: creator_user_id / creator_account_id, ...)
       (re.compile(r'"((?:creator_)?(?:user|account)_id|chatgpt_account_id|installation_id|host_id)"\s*:\s*"[^"]*"'), r'"\1": "<id>"'),
       (re.compile(r"\buser-[A-Za-z0-9]{16,}\b"), "user-<id>")]
if out.exists(): shutil.rmtree(out)
for f in (run / "raw").rglob("*"):
    if not f.is_file() or f.name == "auth.json": continue
    dst = out / f.relative_to(run / "raw"); dst.parent.mkdir(parents=True, exist_ok=True)
    try: t = f.read_text(encoding="utf-8")
    except UnicodeDecodeError: continue
    for p, r in PAT: t = p.sub(r, t)
    dst.write_text(t, encoding="utf-8")
print(f"sanitized logs -> {out}", file=sys.stderr)
