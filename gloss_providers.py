# -*- coding: utf-8 -*-
import io, os, re
import csv

DATA_DIR = os.path.join("data")

def _detect_cedict_path():
    # Try common filenames in ./data
    if not os.path.isdir(DATA_DIR):
        return None
    candidates = []
    for name in os.listdir(DATA_DIR):
        low = name.lower()
        full = os.path.join(DATA_DIR, name)
        if low.endswith('.gz') and ('cedict' in low):
            print("[cedict] Found compressed file:", full, "→ please gunzip it first")
        if ('cedict' in low) and (low.endswith('.txt') or '.' not in name):
            candidates.append(full)
    # Prefer the longest filename (usually the official cedict_1_0_ts_utf-8_mdbg.txt)
    if candidates:
        candidates.sort(key=len, reverse=True)
        return candidates[0]
    # Fallback to a plain "cedict" path if user set it manually
    p = os.path.join(DATA_DIR, "cedict")
    return p if os.path.isfile(p) else None

_cedict_map = None
_brackets = re.compile(r"\[.*?\]\s*")  # strip pinyin in [..]
_slashes = re.compile(r"\s*/\s*")      # split senses

_WORDS_HK_PATH = os.path.join("data", "wordslist.csv")
_words_hk_set = None  # set of valid Cantonese headwords

def _load_cedict():
    global _cedict_map
    if _cedict_map is not None:
        return _cedict_map
    m = {}
    cedict_path = _detect_cedict_path()
    if not cedict_path or not os.path.isfile(cedict_path):
        _cedict_map = m
        return m
    with io.open(cedict_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line or line.startswith("#"):
                continue
            # Format: Traditional Simplified [pinyin] /sense1/ sense2/...
            # We'll key by Traditional AND Simplified
            try:
                head, glosses = line.split("/", 1)
            except ValueError:
                continue
            head = _brackets.sub("", head).strip()
            parts = head.split()
            if len(parts) < 2:
                continue
            trad, simp = parts[0], parts[1]
            senses = _slashes.split(glosses.strip("/ \n"))
            if senses:
                # keep a short, readable gloss
                text = "; ".join(senses[:3])
                for k in (trad, simp):
                    m.setdefault(k, text)
    _cedict_map = m
    return m

def _load_words_hk_set():
    global _words_hk_set
    if _words_hk_set is not None:
        return _words_hk_set
    s = set()
    if os.path.isfile(_WORDS_HK_PATH):
        try:
            with io.open(_WORDS_HK_PATH, "r", encoding="utf-8") as f:
                rdr = csv.reader(f)
                for row in rdr:
                    if not row:
                        continue
                    head = row[0].strip()
                    # skip header-like rows
                    if not head or head.lower() in ("word", "headword", "written", "characters"):
                        continue
                    s.add(head)
        except Exception:
            s = set()
    _words_hk_set = s
    return s

_WORDS_HK_FULL_PATH = os.path.join("data", "words_hk.csv")
_words_hk_gloss = None  # dict: hanzi -> english gloss (string)

def _find_header(colnames, candidates):
    for c in candidates:
        for name in colnames:
            if name.strip().lower() == c:
                return name
    return None

def _extract_first_eng(text: str) -> str:
    """Extract the first English gloss from a words.hk explanation blob.
    If lines start with 'eng:', return the first such line (without the prefix).
    Otherwise, return the first ASCII-dominant chunk as a fallback.
    """
    if not text:
        return ""
    t = text.strip()
    lines = [ln.strip() for ln in t.splitlines() if ln.strip()]
    for ln in lines:
        if ln.lower().startswith('eng:'):
            return " ".join(ln[4:].strip().split())
    # Remove obvious Cantonese/YUE markers
    lines = [ln for ln in lines if not ln.lower().startswith('yue:')]
    candidate = " ".join(lines)
    ascii_only = ''.join(ch if 32 <= ord(ch) < 127 else ' ' for ch in candidate)
    ascii_only = " ".join(ascii_only.split())
    return ascii_only

def _load_words_hk_gloss():
    """Load words.hk export into {hanzi -> english_gloss}.
    Supports two formats:
      (A) Proper CSV with headers (e.g., 'word', 'english', ...)
      (B) Headerless CSV where each row is:
          id, "<hanzi>:<jyutping>", english, variant?, review_status, visibility
    Also detects if the file is actually HTML (download page) and skips it.
    """
    global _words_hk_gloss
    if _words_hk_gloss is not None:
        return _words_hk_gloss

    d = {}
    if not os.path.isfile(_WORDS_HK_FULL_PATH):
        _words_hk_gloss = d
        return d

    try:
        # Peek to detect accidental HTML
        with io.open(_WORDS_HK_FULL_PATH, "r", encoding="utf-8", errors="replace") as fpeek:
            head = fpeek.read(2048)
        if "<html" in head.lower() or "<head" in head.lower() or "<meta" in head.lower():
            print("[words.hk] 'data/words_hk.csv' appears to be HTML (download page), not the CSV export. Skipping.")
            _words_hk_gloss = d
            return d

        # Decide if it looks like headered CSV by inspecting the first line
        with io.open(_WORDS_HK_FULL_PATH, "r", encoding="utf-8", errors="replace") as f:
            first_line = f.readline().strip().lower()

        looks_headered = any(k in first_line for k in ("word", "english", "definition", "headword", "characters", "詞條", "字詞"))

        if looks_headered:
            # Headered CSV path
            with io.open(_WORDS_HK_FULL_PATH, "r", encoding="utf-8") as f2:
                dr = csv.DictReader(f2)
                cols = [c for c in (dr.fieldnames or [])]
                hanzi_col = _find_header(cols, ("word", "headword", "written", "characters", "詞條", "字詞"))
                eng_col   = _find_header(cols, ("english", "eng", "definition_en", "gloss_en", "explanation_en", "explanations_en"))
                if not hanzi_col or not eng_col:
                    _words_hk_gloss = d
                    return d
                for row in dr:
                    if not row:
                        continue
                    hanzi = (row.get(hanzi_col) or "").strip()
                    gloss_raw = (row.get(eng_col) or "").strip()
                    if not hanzi or not gloss_raw or gloss_raw == "未有內容 NO DATA":
                        continue
                    gloss = _extract_first_eng(gloss_raw)
                    if gloss:
                        d.setdefault(hanzi, gloss)
            _words_hk_gloss = d
            return d

        # Headerless CSV path
        with io.open(_WORDS_HK_FULL_PATH, "r", encoding="utf-8", errors="replace") as f3:
            rdr = csv.reader(f3)
            for row in rdr:
                if not row:
                    continue
                joined = ",".join(row).strip()
                if not joined:
                    continue
                # Skip obvious metadata rows
                if "Generated" in joined and "ALL RIGHTS RESERVED" in joined:
                    continue
                # Expect at least: id, "hanzi:jyutping", english
                if len(row) < 3:
                    continue
                head = (row[1] or "").strip().strip('"')
                if ":" in head:
                    hanzi = head.split(":", 1)[0].strip()
                else:
                    hanzi = head
                eng_raw = (row[2] or "").strip()
                if not hanzi or not eng_raw or eng_raw == "未有內容 NO DATA":
                    continue
                gloss = _extract_first_eng(eng_raw)
                if gloss:
                    d.setdefault(hanzi, gloss)
    except Exception as e:
        print("[words.hk] failed to parse:", e)
        d = {}

    _words_hk_gloss = d
    return d

def _is_rare_cjk_char(ch: str) -> bool:
    # Penalize Extension blocks and non-CJK codepoints
    cp = ord(ch)
    # Basic CJK Unified Ideographs
    if 0x4E00 <= cp <= 0x9FFF:
        return False
    # Extension A (still fairly common) -> mild penalty
    if 0x3400 <= cp <= 0x4DBF:
        return True
    # Other extensions or non-CJK -> strong penalty
    return True

def _contains_cjk(s: str) -> bool:
    for ch in s:
        cp = ord(ch)
        if 0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF or 0x20000 <= cp <= 0x2EBEF:
            return True
    return False

def _english_only(gloss: str) -> str:
    # Remove pinyin blocks in square brackets and strip obvious cross-refs with CJK
    g = _brackets.sub("", gloss)
    # Drop pipe-separated CJK references (e.g., 礙|碍)
    if _contains_cjk(g):
        # Keep ASCII letters, digits, spaces, and punctuation, drop CJK blocks entirely
        g = "".join(ch for ch in g if ord(ch) < 128)
    # Normalize whitespace
    return " ".join(g.split())

def _clean_gloss(gloss: str) -> str:
    # Keep the first sense; strip common noisy prefixes
    g = gloss.split(";")[0].strip()
    for prefix in ("variant of ", "old variant of ", "(Cant.) ", "(dialect) "):
        if g.startswith(prefix):
            g = g[len(prefix):].strip()
    g = _english_only(g)
    return g

def _score_segment(seg: str, gloss: str) -> int:
    """Heuristic score: prefer longer segments, penalize rare single chars and noisy glosses."""
    score = 0
    L = len(seg)
    score += L * 10          # strong preference for longer matches (multi‑char words/phrases)
    if L == 1:
        score -= 8           # penalize single-character matches
        if _is_rare_cjk_char(seg):
            score -= 12      # extra penalty for rare/extensional chars
    g = gloss.lower()
    if g.startswith("variant of ") or g.startswith("old variant of "):
        score -= 6           # downweight variant explanations
    if not gloss:
        score -= 15  # avoid empty/garbage glosses
    return score

def data_status():
    """Return a dict with counts and detected paths for debugging."""
    cedict_path = _detect_cedict_path()
    m = _load_cedict()
    whk_set = _load_words_hk_set()
    whk_gl = _load_words_hk_gloss()
    return {
        'cedict_path': cedict_path,
        'cedict_entries': len(m),
        'words_hk_headwords': len(whk_set),
        'words_hk_gloss_entries': len(whk_gl),
    }

def gloss_from_hanzi(hanzi: str) -> str:
    m = _load_cedict()
    whk = _load_words_hk_set()
    whk_gloss = _load_words_hk_gloss()
    if not m and not whk_gloss:
        print("[gloss] No CEDICT or words.hk gloss data loaded. Place an unzipped CEDICT .txt in ./data (e.g., cedict_1_0_ts_utf-8_mdbg.txt) or a real words_hk.csv export.")
    if not hanzi:
        return ""

    # 0) Prefer words.hk full export if available
    if hanzi in whk_gloss:
        return whk_gloss[hanzi]

    # 1) Direct lookup of the whole string
    if hanzi in m:
        direct = _clean_gloss(m[hanzi])
        if direct:
            return direct

    # 2) Greedy segmentation with heuristic scoring at each step
    out = []
    i = 0
    n = len(hanzi)
    while i < n:
        best = None           # (score, end_index, cleaned_gloss)
        j = n
        while j > i:
            seg = hanzi[i:j]
            # Prefer words.hk gloss when available
            if seg in whk_gloss:
                cg = whk_gloss[seg]
                sc = _score_segment(seg, cg) + 25  # strong bonus for words.hk with gloss
                if seg in whk:
                    sc += 10  # additional bonus if also a headword
                if (best is None) or (sc > best[0]):
                    best = (sc, j, cg)
            else:
                gloss = m.get(seg)
                if gloss:
                    cg = _clean_gloss(gloss)
                    if not cg:
                        j -= 1
                        continue
                    sc = _score_segment(seg, cg)
                    if seg in whk:
                        sc += 20  # prefer segments that are actual words.hk headwords
                    if (best is None) or (sc > best[0]):
                        best = (sc, j, cg)
            j -= 1
        if best is not None:
            out.append(best[2])
            i = best[1]
        else:
            # Unknown char: keep visible but move on
            out.append(hanzi[i])
            i += 1

    result = "; ".join(out).strip()
    if not result or _contains_cjk(result):
        return "(no English meaning found)"
    return result
