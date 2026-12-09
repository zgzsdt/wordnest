# -*- coding: utf-8 -*-
"""全栈版全流程验证：登录 -> 首页 -> REST API 增删改查（含多义/近义/搭配级联）
   -> 形近词/词缀数据 -> 登出，用 Flask test_client 真实走接口"""
import sys, os, sqlite3 as _sq

BASE = r'C:\Users\27916\Desktop\求职\第一个项目——英语单词'
sys.path.insert(0, BASE)
os.chdir(BASE)
from app import app, init_db

init_db()
app.config["TESTING"] = True
c = app.test_client()
passed = []
def ok(name, cond):
    passed.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)

def jpost(path, payload):
    return c.post(path, json=payload)

# ---------- 登录 ----------
r = c.get("/api/words")
ok("未登录访问API返回401", r.status_code == 401)
r = c.get("/", follow_redirects=True)
ok("未登录访问首页被重定向到登录页", "欢迎回来" in r.get_data(as_text=True))
r = c.post("/login", data={"username": "26101720725", "password": "wrong"}, follow_redirects=True)
ok("错误密码登录失败", "用户名或密码错误" in r.get_data(as_text=True))
r = c.post("/login", data={"username": "26101720725", "password": "26101720725"}, follow_redirects=True)
txt = r.get_data(as_text=True)
ok("演示账号登录成功并进入词群首页", r.status_code == 200 and "词群学习" in txt and "26101720725" in txt)

# ---------- 数据查询 ----------
r = c.get("/api/words")
j = r.get_json()
words = j["words"]
ok("GET /api/words 返回单词列表", j["ok"] and len(words) >= 20)
w_access = next((w for w in words if w["word"] == "access"), None)
ok("access 含 3 个义项（一词多义）", w_access and len(w_access["senses"]) == 3)
ok("access 含近义词（一义多词）", w_access and len(w_access["synonyms"]) >= 3)
ok("access 含搭配", w_access and len(w_access["collocations"]) >= 3)
w_greedy = next((w for w in words if w["word"] == "greedy"), None)
ok("greedy 含 2 个义项", w_greedy and len(w_greedy["senses"]) == 2)
ok("greedy 义项含例句与翻译", w_greedy and w_greedy["senses"][0]["example_zh"])

r = c.get("/api/simdata")
j = r.get_json()
ok("GET /api/simdata 返回 124 组形近词", j["ok"] and len(j["groups"]) == 124)
ok("GET /api/simdata 返回补充词条", j["ok"] and len(j["extra"]) >= 700)
r = c.get("/api/affixes")
j = r.get_json()
af = j["affixes"]
ok("GET /api/affixes 返回前缀/后缀/词根", j["ok"]
   and af.get("prefix") and af.get("suffix") and af.get("root")
   and af["root"].get("cess") == "走，去")

# ---------- 增（带义项/近义/搭配） ----------
payload = {
    "word": "python", "phonetic": "/ˈpaɪθɑːn/", "pos": "n.",
    "meaning": "蟒蛇；Python 编程语言",
    "example": "Python is easy to learn.", "example_zh": "Python 很容易学。",
    "senses": [
        {"sense_no": 1, "pos": "n.", "meaning": "蟒蛇",
         "example": "The python is a big snake.", "example_zh": "蟒蛇是一种大蛇。"},
        {"sense_no": 2, "pos": "n.", "meaning": "Python 编程语言",
         "example": "He codes in Python.", "example_zh": "他用 Python 写代码。"},
    ],
    "synonyms": [
        {"meaning": "蟒蛇", "syn_word": "boa", "syn_meaning": "n. 蟒，王蛇"},
        {"meaning": "蟒蛇", "syn_word": "serpent", "syn_meaning": "n. 蛇（文）"},
    ],
    "collocations": [
        {"phrase": "Python course", "meaning": "Python 课程",
         "example": "I joined a Python course.", "example_zh": "我报了 Python 课程。"},
    ],
}
r = jpost("/api/words", payload)
ok("POST 添加单词（含义项/近义/搭配）成功", r.status_code == 200 and r.get_json()["ok"])
pid = r.get_json()["id"]

r = c.get("/api/words")
w_py = next((w for w in r.get_json()["words"] if w["id"] == pid), None)
ok("新词入库且 2 义项 2 近义 1 搭配", w_py and len(w_py["senses"]) == 2
   and len(w_py["synonyms"]) == 2 and len(w_py["collocations"]) == 1)
ok("新词例句翻译已保存", w_py and w_py["example_zh"] == "Python 很容易学。")

# ---------- 改 ----------
payload["meaning"] = "蟒蛇；Python 语言（改）"
payload["senses"] = payload["senses"][:1]
payload["synonyms"] = []
payload["collocations"] = payload["collocations"] + [
    {"phrase": "Python developer", "meaning": "Python 开发者",
     "example": "", "example_zh": ""}]
r = c.put("/api/words/%d" % pid, json=payload)
ok("PUT 更新成功", r.status_code == 200 and r.get_json()["ok"])
r = c.get("/api/words")
w_py = next((w for w in r.get_json()["words"] if w["id"] == pid), None)
ok("更新后 1 义项 0 近义 2 搭配", w_py and len(w_py["senses"]) == 1
   and len(w_py["synonyms"]) == 0 and len(w_py["collocations"]) == 2)

# ---------- 校验 ----------
r = jpost("/api/words", {"word": "", "meaning": ""})
ok("空单词被拦截", r.status_code == 400)
r = c.put("/api/words/999999", json=payload)
ok("更新不存在单词返回404", r.status_code == 404)

# ---------- 删（级联） ----------
r = c.delete("/api/words/%d" % pid)
ok("DELETE 删除成功", r.status_code == 200 and r.get_json()["ok"])
r = c.get("/api/words")
ok("删除后列表不含 python", all(w["id"] != pid for w in r.get_json()["words"]))
_conn = _sq.connect(os.path.join(BASE, "words.db"))
_left = (_conn.execute("SELECT COUNT(*) FROM word_senses WHERE word_id=?",
                       (pid,)).fetchone()[0]
         + _conn.execute("SELECT COUNT(*) FROM word_synonyms WHERE word_id=?",
                         (pid,)).fetchone()[0]
         + _conn.execute("SELECT COUNT(*) FROM word_collocations WHERE word_id=?",
                         (pid,)).fetchone()[0])
_conn.close()
ok("级联删除：义项/近义/搭配无残留", _left == 0)

# ---------- 注册 ----------
r = c.post("/register", data={"username": "test01", "password": "abc123",
                              "confirm": "abc123"}, follow_redirects=True)
ok("注册新用户成功", "注册成功" in r.get_data(as_text=True))
r = c.post("/register", data={"username": "test01", "password": "abc123",
                              "confirm": "abc123"}, follow_redirects=True)
ok("重复用户名被拦截", "已被注册" in r.get_data(as_text=True))

# ---------- 朗文英英释义 ----------
r = c.get("/api/def/access")
j = r.get_json()
ok("朗文释义缓存命中 access", j["ok"] and j.get("from_cache")
   and len(j["senses"]) == 13)
ok("朗文释义为英文定义", j["senses"][0]["def"].startswith("the right to enter"))
# 先清掉 accent 缓存，验证"实时抓取 + 写缓存"全链路
conn = _sq.connect(os.path.join(BASE, "words.db")); conn.execute(
    "DELETE FROM word_defs WHERE word='accent'"); conn.commit(); conn.close()
r = c.get("/api/def/accent")
j = r.get_json()
ok("实时抓取 accent 得到 5 个英英义项", j["ok"] and not j.get("from_cache")
   and len(j["senses"]) == 5)
r = c.get("/api/def/accent")
j = r.get_json()
ok("第二次查询 accent 命中缓存", j["ok"] and j.get("from_cache")
   and len(j["senses"]) == 5)
r = c.get("/api/def/zzzznotawordxyz")
ok("不存在的词返回空义项", r.get_json()["ok"] and r.get_json()["senses"] == [])

# ---------- 登出 ----------
r = c.get("/logout", follow_redirects=True)
ok("登出成功回到登录页", "欢迎回来" in r.get_data(as_text=True))
r = c.get("/api/words")
ok("登出后API再次返回401", r.status_code == 401)

n_fail = sum(1 for _, v in passed if not v)
print("\n== 结果: %d/%d 通过 ==" % (len(passed) - n_fail, len(passed)))

# 清理测试数据
_conn = _sq.connect(os.path.join(BASE, "words.db"))
_conn.execute("DELETE FROM users WHERE username='test01'")
_conn.commit()
_conn.close()
sys.exit(1 if n_fail else 0)
