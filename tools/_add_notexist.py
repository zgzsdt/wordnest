"""两条「加了却看不见」的链路：
  A. 近义加一个词库里没有的词 —— GET 有 EXISTS 过滤，可能加完就消失
  B. 形近加一个词库里没有的词 —— 不过滤，应该能显示
另外做对照组：加词库里已有的词，两边都该正常出现。
"""
import os, sys, shutil, sqlite3, json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
TMP = os.path.join(os.environ.get("TEMP", "/tmp"), "wnbatch")
os.makedirs(TMP, exist_ok=True)
COPY = os.path.join(TMP, "words_addtest.db")
shutil.copyfile(os.path.join(ROOT, "words.db"), COPY)
os.environ["WORDS_DB"] = COPY

import app as A

con = sqlite3.connect(COPY)
uid = con.execute("SELECT id FROM users ORDER BY id LIMIT 1").fetchone()[0]
con.close()

cli = A.app.test_client()
with cli.session_transaction() as ss:
    ss["user_id"] = uid

WID = 89  # work
j = cli.get("/api/word/%d" % WID).get_json()["word"]
base = {
    "word": j["word"], "phonetic": j["phonetic"], "pos": j["pos"], "meaning": j["meaning"],
    "level": j["level"], "example": j["example"], "example_zh": j["example_zh"],
    "themes": (j.get("theme") or {}).get("names") or [],
    "senses": [{"sense_no": i, "pos": s["pos"], "meaning": s["meaning"],
                "example": s["example"], "example_zh": s["example_zh"]}
               for i, s in enumerate(j["senses"], 1)],
    "synonyms": [], "collocations": [],
    "similar": [{"word": s["word"], "phonetic": s["phonetic"], "pos": s["pos"],
                 "meaning": s["meaning"]} for s in j["similar"]],
}
for i, s in enumerate(j["senses"], 1):
    for x in s["synonyms"]:
        base["synonyms"].append({"sense_no": i, "meaning": s["meaning"], "syn_word": x["syn_word"],
                                 "syn_meaning": x["syn_meaning"], "kind": x["kind"]})

print("基线：近义 %d 条，形近 %d 条" % (len(base["synonyms"]), len(base["similar"])))

# A. 加一个词库里没有的近义词
p = json.loads(json.dumps(base))
p["synonyms"].append({"sense_no": 1, "meaning": base["senses"][0]["meaning"],
                      "syn_word": "zzznotexist", "syn_meaning": "测试用", "kind": "synonym"})
print("A) PUT 加不存在的近义 →", cli.put("/api/word/%d" % WID, json=p).status_code)
j2 = cli.get("/api/word/%d" % WID).get_json()["word"]
shown = [x["syn_word"] for s in j2["senses"] for x in s["synonyms"]]
print("   页面上看得到吗：", "zzznotexist" in shown)
con = sqlite3.connect(COPY)
print("   库里存了吗：",
      bool(con.execute("select 1 from word_synonyms where word_id=? and syn_word='zzznotexist'",
                       (WID,)).fetchone()))
con.close()

# B. 加一个词库里没有的形近词
p = json.loads(json.dumps(base))
p["similar"] = base["similar"] + [{"word": "zzzsim", "phonetic": "", "pos": "", "meaning": ""}]
print("B) PUT 加不存在的形近 →", cli.put("/api/word/%d" % WID, json=p).status_code)
j3 = cli.get("/api/word/%d" % WID).get_json()["word"]
print("   页面上看得到吗：", "zzzsim" in [s["word"].lower() for s in j3["similar"]])

# C. 对照组：加词库里已有的词（strict / strictest）
p = json.loads(json.dumps(base))
p["synonyms"].append({"sense_no": 1, "meaning": base["senses"][0]["meaning"],
                      "syn_word": "labor", "syn_meaning": "劳动", "kind": "synonym"})
print("C) PUT 加存在的近义 labor →", cli.put("/api/word/%d" % WID, json=p).status_code)
j4 = cli.get("/api/word/%d" % WID).get_json()["word"]
print("   页面上看得到吗：", "labor" in [x["syn_word"] for s in j4["senses"] for x in s["synonyms"]])