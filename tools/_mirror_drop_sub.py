"""把镜像词的两个子话题撤掉，只留一个总的「镜像词」。

用户要求：不分类，只在一个总话题里；并且同一对镜像词要挨着排（好对照记）。
排序逻辑在 app.py 的 api_theme 里做，这里只清话题字段。
"""
import sqlite3

c = sqlite3.connect("words.db")
c.row_factory = sqlite3.Row

DROP = ("镜像词·三字母", "镜像词·四字母以上")


def strip(theme):
    parts = [p for p in (theme or "").split(",") if p and p not in DROP]
    return ",".join(parts)


rows = c.execute("select id, word, theme from words where theme like '%镜像词%'").fetchall()
n = 0
for r in rows:
    new = strip(r["theme"])
    if new != (r["theme"] or ""):
        c.execute("update words set theme=? where id=?", (new, r["id"]))
        n += 1
print(f"words 改 {n} 行")

oked = 0
for r in c.execute("select word_id, themes from theme_overrides where themes like '%镜像词%'"):
    new = strip(r["themes"])
    if new != (r["themes"] or ""):
        c.execute("update theme_overrides set themes=?, updated_at=datetime('now','localtime') "
                  "where word_id=?", (new, r["word_id"]))
        oked += 1
print(f"theme_overrides 改 {oked} 行")
c.commit()

print("\n== 剩余话题 ==")
for r in c.execute("select theme, count(*) n from words where theme like '%镜像词%' group by theme"):
    print(f"  {r['theme']}  ({r['n']})")

print("\n== 抽查 ==")
for w in ("dog", "war", "drawer"):
    r = c.execute("select word, theme from words where word=?", (w,)).fetchone()
    print(f"  {r['word']:<8} {r['theme']}")
c.close()