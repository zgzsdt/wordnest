"""按行删掉首页（学习概览）的「词群图」卡片与它的绘制入口。

只动 static/app.js 这一处：
  1. 首页模板里 <div class="card"> + 词群图标题 + #graph + legend 那 7 行
  2. pageHome() 末尾的 drawGraph();
  3. drawGraph() 函数本身（原来只有首页在调）
布局工具 layout() / separateByLabels() 保留：它们是纯函数，词群图页将来可能复用。

词群图页（#/atlas）走的是 /api/word/<id>，跟这里的 /api/graph 没有关系，不受影响。
"""
import io
import shutil

P = "static/app.js"
shutil.copy(P, P + ".before-rmhomegraph.bak")

with io.open(P, encoding="utf-8") as f:
    lines = f.read().split("\n")

print("原始行数：", len(lines))


def find(pred, start=0):
    for k in range(start, len(lines)):
        if pred(lines[k]):
            return k
    raise SystemExit("找不到目标")


# --- 1. 卡片块 ---
head = find(lambda l: "<h2>词群图</h2>" in l)
card_start = head - 1
assert '<div class="card">' in lines[card_start], lines[card_start]
card_end = find(lambda l: l.strip() == '"</div>" +', head + 1)
print(f"删除卡片模板：{card_start + 1}-{card_end + 1} 行")
for k in range(card_start, card_end + 1):
    print("   -", lines[k].strip()[:70])
del lines[card_start:card_end + 1]

# --- 2. drawGraph() 调用 ---
call = find(lambda l: l.strip() == "drawGraph();")
print(f"删除调用：{call + 1} 行 -> {lines[call].strip()}")
del lines[call]

# --- 3. drawGraph 函数 ---
fn = find(lambda l: l.strip().startswith("async function drawGraph()"))
fn_end = fn
while lines[fn_end].strip() != "}":
    fn_end += 1
print(f"删除函数：{fn + 1}-{fn_end + 1} 行（{fn_end - fn + 1} 行）")
del lines[fn:fn_end + 1]

with io.open(P, "w", encoding="utf-8", newline="\n") as f:
    f.write("\n".join(lines))

print("现在行数：", len(lines))
print("备份：static/app.js.before-rmhomegraph.bak")