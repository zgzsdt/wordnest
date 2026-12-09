# -*- coding: utf-8 -*-
"""朗文当代词典（LDOCE）英英释义抓取解析模块。

仅供个人学习使用：按需抓取单词的英文释义（English-English definition）
与英文例句，解析后缓存进本地 SQLite，避免重复请求。
"""
import re
import html as htmllib
import urllib.parse
import urllib.request

UA = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/120.0 Safari/537.36"),
    "Accept-Language": "en-US,en;q=0.9",
}

SPEAKER_RE = re.compile(r'<span[^>]*class="speaker[^>]*>.*?</span>', re.S)
TAG_RE = re.compile(r"<[^>]+>")

# 主域名与备用域名：主站偶发超时/跳转时自动换一个再试
HOSTS = ("www.ldoceonline.com", "ldoceonline.com")


def clean(s):
    s = TAG_RE.sub("", s or "")
    s = htmllib.unescape(s)
    return re.sub(r"\s+", " ", s).strip()


def word_path(word):
    """词形转 URL 路径：process → process；take off → take-off"""
    return urllib.parse.quote(word.lower().strip().replace(" ", "-"))


def page_url(word, host=None):
    """该词在朗文官网的地址（去掉 #google_vignette 之类的锚点，只留干净网址）"""
    host = host or HOSTS[0]
    return "https://" + host + "/dictionary/" + word_path(word)


def fetch_page(word, timeout=8):
    """抓取朗文单词页 HTML：依次尝试主域名与备用域名，全失败返回 None"""
    for host in HOSTS:
        req = urllib.request.Request(page_url(word, host), headers=UA)
        try:
            return urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "ignore")
        except Exception:
            continue
    return None


def entry_phon(entry):
    """取词条音标：PronCodes 里的第一段 /…/（后面 $ 开头是美音变体）"""
    i = entry.find('class="PronCodes">')
    if i < 0:
        return ""
    seg = clean(entry[i:i + 300])
    m = re.search(r"/[^/]{1,60}/", " " + seg)
    if not m:
        return ""
    # $ 之后是美音变体，这里只保留英音
    p = m.group(0).split("$")[0].strip()
    if not p.startswith("/"):
        p = "/" + p
    if not p.endswith("/"):
        p = p.rstrip() + "/"
    return p


def parse_page(html_text):
    """解析整页：返回 {"senses": [...], "phon": "音标"}（义项保持词典频率序）"""
    if not html_text:
        return {"senses": [], "phon": ""}
    senses = []
    phon = ""
    for entry in re.split(r'(?=<span class="ldoceEntry Entry")', html_text)[1:]:
        m_pos = re.search(r'class="POS">(.*?)</span>', entry, re.S)
        pos = clean(m_pos.group(1)) if m_pos else ""
        if not phon:
            phon = entry_phon(entry)
        # 词条级常用度：●●● 核心词等级 + S1/W1 等频率标记
        freqs = [{"code": clean(x), "title": clean(
            re.search(r'title="([^"]+)"', x).group(1))}
            for x in re.findall(r'<span class="FREQ"[^>]*>.*?</span>', entry, re.S)
            if re.search(r'title="([^"]+)"', x)]
        m_level = re.search(r'class="tooltip LEVEL"[^>]*>(.*?)</span>', entry, re.S)
        level = m_level.group(1).count("●") if m_level else 0
        for sp in re.split(r'(?=<span class="Sense")', entry)[1:]:
            m_def = re.search(r'class="DEF">(.*?)</span>', sp, re.S)
            if not m_def:
                continue
            definition = clean(m_def.group(1))
            if not definition:
                continue
            # 剥掉例句前的播放器 span，避免嵌套 </span> 截断
            sp2 = SPEAKER_RE.sub(" ", sp)
            examples = [clean(x) for x in re.findall(
                r'class="EXAMPLE">(.*?)</span>', sp2, re.S)]
            examples = [x for x in examples if x and len(x) > 3][:3]
            senses.append({"pos": pos, "def": definition, "examples": examples,
                           "freqs": freqs, "level": level})
    return {"senses": senses, "phon": phon}


def parse_senses(html_text):
    """兼容旧调用：只返回义项列表"""
    return parse_page(html_text)["senses"]


def lookup(word, timeout=8):
    """查一个词的英英释义：返回 {"senses":[...], "phon":"/.../", "url": ...} 或 None"""
    page = fetch_page(word, timeout)
    if page is None:
        return None
    parsed = parse_page(page)
    if not parsed["senses"]:
        return None
    return {"senses": parsed["senses"], "phon": parsed["phon"], "url": page_url(word)}
