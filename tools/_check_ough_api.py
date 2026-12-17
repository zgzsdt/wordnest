import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("WORDS_DB", os.path.join(ROOT, "words.db"))
os.chdir(ROOT)
import app as m

c = m.app.test_client()
with c.session_transaction() as s:
    s["user_id"] = 1

for wid in (2550, 3705, 1494):
    r = c.get(f"/api/word/{wid}")
    j = r.get_json()
    w = j.get("word") or {}
    sim = w.get("similar") or []
    print(f"\n#{wid} {w.get('word')}  形近 {len(sim)} 个")
    for x in sim:
        print("   ", x.get("word"), "| word_id=", x.get("word_id"), "|", x.get("reason"))