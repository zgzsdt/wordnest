"""100 个词 × 三轮「按钮到底好不好使」的批量体检。

走的是真实的 PUT/GET 路由（Flask test_client，带登录 session），payload 照前端
saveEdit() 的拼法组装 —— 前端就是把 GET 回来的东西原样拼回去，所以这里也一样，
这样才能测出用户点「保存到数据库」时真正发生的事。

三轮：
  round 1  常规删除：形近删 1 个、近义删 1 个、搭配删 1 个、义项删最后 1 个（若 >1）、等级清空
  round 2  全删空：形近/近义/搭配全清、义项只留第 1 个、等级清空、话题全取消
           （actress 那种「删光了却删不掉」的边界）
  round 3  加回恢复：把原来的一整套加回去，必须跟删除前一模一样

每轮独立副本，互不污染。
用法：python tools/batch_btn_audit.py --round 1 --n 100
"""
import argparse, json, os, random, shutil, sqlite3, sys, traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)


def build_copy(tag):
    tmp = os.path.join(os.environ.get("TEMP", "/tmp"), "wnbatch")
    os.makedirs(tmp, exist_ok=True)
    p = os.path.join(tmp, "words_%s.db" % tag)
    shutil.copyfile(os.path.join(ROOT, "words.db"), p)
    return p


def pick_words(db, n):
    """分层抽样：有搭配的 / 多义项的 / 在形近组里的 / 只有拼写邻居的，各取一份再并起来。"""
    picked = []

    def add(sql, limit):
        for r in db.execute(sql).fetchall():
            if r[0] not in picked:
                picked.append(r[0])
            if len(picked) >= limit:
                return

    add("SELECT DISTINCT word_id FROM word_collocations ORDER BY word_id", 25)
    add("SELECT word_id FROM word_senses GROUP BY word_id HAVING COUNT(*)>=2 "
        "ORDER BY COUNT(*) DESC, word_id", 45)
    add("SELECT DISTINCT word_id FROM similar_words WHERE word_id IS NOT NULL "
        "ORDER BY word_id", 70)
    # 等级、话题这两列只有少数词有，不专门挑就测不到「清空 / 恢复」
    add("SELECT id FROM words WHERE COALESCE(level,'')<>'' ORDER BY id", 80)
    add("SELECT id FROM words WHERE COALESCE(theme,'')<>'' ORDER BY id", 90)
    add("SELECT w.id FROM words w WHERE NOT EXISTS (SELECT 1 FROM similar_words s "
        "WHERE s.word_id=w.id) ORDER BY w.id DESC", n)
    random.seed(SEED)
    rest = [r[0] for r in db.execute("SELECT id FROM words ORDER BY RANDOM()")]
    for x in rest:
        if len(picked) >= n:
            break
        if x not in picked:
            picked.append(x)
    return picked[:n]


def build_payload(j):
    """照 static/app.js 里 saveEdit() 的拼法，把 GET 的结果拼成 PUT 的 body。"""
    w = j["word"]
    senses = []
    syns = []
    collos = []
    sense_no_of = {}
    for i, s in enumerate(w.get("senses") or [], 1):
        sense_no_of[s["id"]] = i
        senses.append({"sense_no": i, "pos": s.get("pos") or "", "meaning": s.get("meaning") or "",
                       "example": s.get("example") or "", "example_zh": s.get("example_zh") or ""})
        for x in s.get("synonyms") or []:
            syns.append({"sense_no": i, "meaning": s.get("meaning") or "",
                         "syn_word": x.get("syn_word") or "",
                         "syn_meaning": x.get("syn_meaning") or "",
                         "kind": x.get("kind") or "synonym"})
    for x in w.get("orphan_synonyms") or []:
        syns.append({"sense_no": None, "meaning": x.get("meaning") or "",
                     "syn_word": x.get("syn_word") or "",
                     "syn_meaning": x.get("syn_meaning") or "",
                     "kind": x.get("kind") or "synonym"})
    for c in w.get("collocations") or []:
        collos.append({"sense_no": sense_no_of.get(c.get("sense_id")), "phrase": c.get("phrase") or "",
                       "meaning": c.get("meaning") or "", "example": c.get("example") or "",
                       "example_zh": c.get("example_zh") or ""})
    sims = [{"word": s["word"], "phonetic": s.get("phonetic") or "", "pos": s.get("pos") or "",
             "meaning": s.get("meaning") or ""} for s in (w.get("similar") or [])]
    themes = []
    if w.get("theme"):
        themes = list(w["theme"].get("names") or [])
    return {
        "word": w["word"], "phonetic": w.get("phonetic") or "", "pos": w.get("pos") or "",
        "meaning": w.get("meaning") or "", "level": w.get("level") or "",
        "example": w.get("example") or "", "example_zh": w.get("example_zh") or "",
        "themes": themes,
        "senses": senses, "synonyms": syns, "collocations": collos, "similar": sims,
    }


def snap(j):
    w = j["word"]
    syn_names = []
    for s in w.get("senses") or []:
        for x in s.get("synonyms") or []:
            syn_names.append((x.get("syn_word") or "").lower())
    for x in w.get("orphan_synonyms") or []:
        syn_names.append((x.get("syn_word") or "").lower())
    return {
        "senses": len(w.get("senses") or []),
        "syns": sorted(syn_names),
        "collos": sorted((c.get("phrase") or "") for c in (w.get("collocations") or [])),
        "sims": sorted((s.get("word") or "").lower() for s in (w.get("similar") or [])),
        "level": w.get("level") or "",
        "themes": sorted((w.get("theme") or {}).get("names") or []),
        "phonetic": w.get("phonetic") or "",
        "meaning": w.get("meaning") or "",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, default=1)
    ap.add_argument("--n", type=int, default=100)
    ap.add_argument("--out", default="")
    ap.add_argument("--seed", type=int, default=20261210)
    args = ap.parse_args()

    copy = build_copy("r%d" % args.round)
    os.environ["WORDS_DB"] = copy
    import app as A
    import db as D

    con = sqlite3.connect(copy)
    con.row_factory = sqlite3.Row
    uids = [r[0] for r in con.execute("SELECT id FROM users ORDER BY id")]
    uid = uids[0] if uids else 1
    global SEED
    SEED = args.seed
    wids = pick_words(con, args.n)
    con.close()

    A.app.config["TESTING"] = True
    cli = A.app.test_client()
    with cli.session_transaction() as ss:
        ss["user_id"] = uid

    fails, rows, skipped = [], [], []
    cover = {"有近义": 0, "有搭配": 0, "有形近": 0, "多义项": 0, "有等级": 0, "有话题": 0}

    for wid in wids:
        try:
            r0 = cli.get("/api/word/%d" % wid)
            if r0.status_code != 200:
                skipped.append({"wid": wid, "why": "GET %d" % r0.status_code})
                continue
            j0 = r0.get_json()
            base = build_payload(j0)
            s0 = snap(j0)
            word = base["word"]
            if s0["syns"]:
                cover["有近义"] += 1
            if s0["collos"]:
                cover["有搭配"] += 1
            if s0["sims"]:
                cover["有形近"] += 1
            if s0["senses"] > 1:
                cover["多义项"] += 1
            if s0["level"]:
                cover["有等级"] += 1
            if s0["themes"]:
                cover["有话题"] += 1

            if args.round == 1:
                p = json.loads(json.dumps(base))
                if p["similar"]:
                    p["similar"] = p["similar"][1:]
                if p["synonyms"]:
                    p["synonyms"] = p["synonyms"][1:]
                if p["collocations"]:
                    p["collocations"] = p["collocations"][1:]
                if len(p["senses"]) > 1:
                    last_no = p["senses"][-1]["sense_no"]
                    p["senses"] = p["senses"][:-1]
                    # 挂在这个义项上的近义/搭配，行没了就是没了（前端也是这么干的）
                    p["synonyms"] = [x for x in p["synonyms"] if x.get("sense_no") != last_no]
                    p["collocations"] = [x for x in p["collocations"] if x.get("sense_no") != last_no]
                p["level"] = ""

            elif args.round == 2:
                p = json.loads(json.dumps(base))
                p["similar"] = []
                p["synonyms"] = []
                p["collocations"] = []
                p["senses"] = p["senses"][:1]
                p["level"] = ""
                p["themes"] = []

            else:  # round 3：先全清，再把原来的一整套加回来（真·恢复，不是空转的幂等）
                pc = json.loads(json.dumps(base))
                pc["similar"] = []
                pc["synonyms"] = []
                pc["collocations"] = []
                pc["senses"] = pc["senses"][:1]
                pc["level"] = ""
                pc["themes"] = []
                rcl = cli.put("/api/word/%d" % wid, json=pc)
                if rcl.status_code != 200:
                    fails.append({"wid": wid, "word": word, "check": "清空那一步",
                                  "expected": "200", "actual": rcl.status_code})
                    continue
                p = base

            # 期望值一律从「这次提交的 payload」推，不按排序切——GET 的返回顺序
            # 和 sorted 顺序不一样，按排序切会把自己切错位，误判成应用的问题
            expect = {
                "senses": len(p["senses"]),
                "syns": sorted((x["syn_word"] or "").lower() for x in p["synonyms"]),
                "collos": sorted((x["phrase"] or "") for x in p["collocations"]),
                "sims": sorted((x["word"] or "").lower() for x in p["similar"]),
                "level": p["level"],
                "themes": sorted(p["themes"]),
                "phonetic": p["phonetic"],
                "meaning": p["meaning"],
            }

            r1 = cli.put("/api/word/%d" % wid, json=p)
            if r1.status_code not in (200, 201):
                fails.append({"wid": wid, "word": word, "check": "PUT 状态",
                              "expected": "200", "actual": "%d %s" % (r1.status_code, r1.get_data(as_text=True)[:160])})
                continue

            r2 = cli.get("/api/word/%d" % wid)
            if r2.status_code != 200:
                fails.append({"wid": wid, "word": word, "check": "删除后 GET",
                              "expected": "200", "actual": str(r2.status_code)})
                continue
            s1 = snap(r2.get_json())

            for k in ("senses", "syns", "collos", "sims", "level", "themes", "phonetic", "meaning"):
                if s1[k] != expect[k]:
                    fails.append({"wid": wid, "word": word, "check": k,
                                  "expected": expect[k], "actual": s1[k]})
            rows.append({"wid": wid, "word": word, "before": s0, "after": s1})
        except Exception:
            fails.append({"wid": wid, "check": "异常", "detail": traceback.format_exc()[-400:]})

    out = {"round": args.round, "n": len(wids), "ok": len(rows), "fail": len(fails),
           "cover": cover, "skipped": skipped, "fails": fails}
    path = args.out or ("reports/batch_round%d.json" % args.round)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("round %d：测 %d 词，通过 %d，失败 %d，跳过 %d → %s"
          % (args.round, len(wids), len(rows), len(fails), len(skipped), path))
    print("  样本覆盖：", cover)
    for x in fails[:25]:
        print("  ✗", x.get("word"), x.get("wid"), x.get("check"),
              "期望", str(x.get("expected"))[:70], "实际", str(x.get("actual"))[:70])


if __name__ == "__main__":
    main()
