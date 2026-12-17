"""把 effort 的汉语意思补成「努力、力气、精力」。

原先 words / word_senses / similar_words 三处都只写了「努力」，
漏了"力气、精力"这一层（physical/mental energy），chip 上也只显示两个字。
"""
import shutil
import sqlite3

shutil.copy2("words.db", "words.db.before-effort-meaning.bak")

c = sqlite3.connect("words.db")
NEW = "努力、力气、精力"

c.execute("update words set meaning=? where id=526", (NEW,))
c.execute("update word_senses set meaning=? where word_id=526", (NEW,))
c.execute("update similar_words set meaning=? where word_id=526", (NEW,))
c.commit()

print("改后：")
for r in c.execute("select id, meaning from words where id=526"):
    print("  words        ", r)
for r in c.execute("select id, meaning from word_senses where word_id=526"):
    print("  word_senses  ", r)
for r in c.execute("select group_id, meaning from similar_words where word_id=526"):
    print("  similar_words", r)
c.close()