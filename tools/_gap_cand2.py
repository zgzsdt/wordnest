import sqlite3
c = sqlite3.connect("words.db")

def show(title, cond, args):
    print(f"\n== {title} ==")
    rows = c.execute("select word, meaning, pos from words where coalesce(theme,'')='' and " + cond, args).fetchall()
    for w, m, p in rows:
        print(f"  {w:<16} {p or '':<20} {m}")
    print("  合计", len(rows))

show("政治·外交国际关系", "pos='外交、国际关系与条约'", ())
show("政治·声称承认承诺", "pos='声称、承认、否认与承诺'", ())
show("金融·心理态度欲望", "pos='心理态度与欲望'", ())
show("科技·目的计划方法", "pos='目的、计划与方法'", ())
show("科技·真伪虚实", "pos='真伪、虚实与确定性'", ())
c.close()