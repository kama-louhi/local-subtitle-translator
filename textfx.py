"""Keep laughter and net-slang "www" visible in the translation (Chinese or English)."""
import re

_PUNCT = re.compile(r"[\s、。，．,.!！?？…・ー〜~\-（）()「」『』]+")
# 草 only counts as laughter when it stands alone at the end of a sentence
_WWW = re.compile(r"[wｗ]{2,}$|[wｗ]{3,}|[（(]笑[）)]|(?:^|[\s。！!、])草[。！!]*$")


def laugh_zh(text):
    """Chinese rendering for a line that is nothing but laughter, else None."""
    t = _PUNCT.sub("", text).lower()
    if not t:
        return None
    if re.fullmatch(r"[wｗ]+", t) and (len(t) > 1):
        return "www"
    if re.fullmatch(r"[あアぁっッわ]*(?:[はハ][あアぁっッ]*){2,}", t):
        n = min(max(len(re.findall("[はハ]", t)), 2), 10)
        return ("啊" if t[0] in "あアぁ" else "") + "哈" * n
    if re.fullmatch(r"(?:[ふフ]っ?){2,}", t):
        return "呵呵呵"
    if re.fullmatch(r"(?:[へヘ]っ?){2,}", t):
        return "嘿嘿嘿"
    if re.fullmatch(r"(?:[ひヒ]っ?){2,}", t):
        return "嘻嘻嘻"
    if re.fullmatch(r"(?:a?ha){2,}h?", t):
        return "哈哈哈"
    if re.fullmatch(r"草+", t):
        return "笑死www"
    return None


_EN_LAUGH = {"呵呵呵": "Hehehe", "嘿嘿嘿": "Heh heh heh", "嘻嘻嘻": "Hee hee hee", "www": "lol", "笑死www": "lol"}


def laugh(text, target="zh"):
    zh = laugh_zh(text)
    if zh is None or target != "en":
        return zh
    return _EN_LAUGH.get(zh) or ("A" if zh.startswith("啊") else "") + "ha" * min(zh.count("哈"), 6)


def with_www(src, out, target="zh"):
    """If the original line carries www / (笑) and the translation lost it, put it back."""
    if not out or not _WWW.search(src.strip()):
        return out
    if target == "en":
        return out if re.search(r"(?i)lol|lmao|haha|[wｗ]{2}", out) else out + " lol"
    return out if re.search(r"[wｗ]{2}|笑", out) else out + "www"
