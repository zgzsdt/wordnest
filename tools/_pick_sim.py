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

words = ["dark", "date", "bare", "care", "dear", "fare", "rare", "read",
         "adore", "beard", "dread", "dream", "ready", "trade", "door", "dare", "over"]
best = None
for w in words:
    r = c.get("/api/search?q=" + w)
    items = (r.get_json() or {}).get("items") or []
    hit = next((x for x in items if x["word"].lower() == w), None)
    if not hit:
        print(f"{w:<8} 找不到")
        continue
    j = c.get(f"/api/word/{hit['id']}").get_json()
    n = len((j.get("word") or {}).get("similar") or [])
    print(f"{w:<8} id={hit['id']:<5} 形近 {n} 个")
    if n >= 8 and (best is None or n > best[1]):
        best = (w, n, hit["id"])
print("\n用来截图的词：", best)