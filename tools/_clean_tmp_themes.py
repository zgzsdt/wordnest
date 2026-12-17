import sqlite3
c = sqlite3.connect("words.db")
rows = [r[0] for r in c.execute("select name from themes where substr(name,1,1)='_'")]
print("待清理:", rows)
for name in rows:
    for w in c.execute("select id, theme from words where ','||theme||',' like ?", ("%,"+name+",%",)):
        parts = [p.strip() for p in (w["theme"] or "").split(",") if p.strip() != name]
        c.execute("update words set theme=? where id=?", (",".join(parts), w["id"]))
    c.execute("delete from themes where name=?", (name,))
c.commit()
print("剩余话题数:", c.execute("select count(*) from themes").fetchone()[0])
c.close()
