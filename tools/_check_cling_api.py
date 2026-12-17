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

r = c.get("/api/reading-syn")
print("HTTP", r.status_code)
j = r.get_json()
print("总条数", j.get("total"), "组数", len(j.get("cats") or []))
for g in j["cats"]:
    if g["name"] == "坚持":
        print(f"\n【坚持】{g['total']} 条")
        for it in g["items"]:
            print("  ", it["term"], "|", it["zh"], "|", it["tone"], "|", it["note"])
        break
else:
    print("没有「坚持」组")