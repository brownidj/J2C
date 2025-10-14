# -*- coding: utf-8 -*-
import csv
import io
import os
import re
import sys
import unicodedata
from typing import Optional
from openai import OpenAI


from utils_path import resource_path
try:
    from dictionaries import (_DEMO_LEXICON,
                              _IDIOMATIC_MAP,
                              _GENERIC_SENSE_WORDS,
                              _VARIANT_TO_STANDARD,
                              _DO_NOT_ENRICH)
except Exception:
    _DEMO_LEXICON = {}
    _IDIOMATIC_MAP = {}
    _GENERIC_SENSE_WORDS = set()
    _VARIANT_TO_STANDARD = {}
    _DO_NOT_ENRICH = set()

# --- Tunables from settings.py (with safe defaults) -----------------------
try:
    from settings import GENERIC_GLOSS_THRESHOLD, GENERIC_MIN_LENGTH, ENRICH_DEBUG
except Exception:
    # Defaults if settings.py is missing any of these
    GENERIC_GLOSS_THRESHOLD = 0.66   # proportion of generic tokens to trigger enrichment
    GENERIC_MIN_LENGTH = 6           # very short glosses are considered unhelpful
    ENRICH_DEBUG = False

_INTERNAL_WS_RE = re.compile(r"\s+")
_STRIP_PUNCT_RE = re.compile(r"[\s，。！？、,．.·…（）()《》〈〉【】「」『』—\-~]+")
_WORDS_HK_GLOSS = None  # cache
_DEMO_HANZI_TO_EN = None  # cache
_CCCANTO_PATH = os.path.join("data", "cccanto-webdist.txt")
_cccanto_gloss = None  # dict: hanzi -> english
_client = None
# Prevent repeated API key warnings

_warned_no_api = False

# --- Auto-learning of idioms -------------------------------------------------

def _safe_read_dictionaries_source() -> str:
    """Read dictionaries.py source as text; return empty string on failure."""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        p = os.path.join(here, 'dictionaries.py')
        with io.open(p, 'r', encoding='utf-8') as f:
            return f.read()
    except Exception:
        return ""


def _append_to_idiomatic_map_source(hanzi: str, english: str) -> bool:
    """Append an entry to _IDIOMATIC_MAP in dictionaries.py.
    This edits the source file in-place by inserting a line `'    "<hanzi>": "<english>",\n'`
    before the closing `}` of `_IDIOMATIC_MAP = { ... }`.
    Returns True if a change was made, False otherwise.
    """
    if not hanzi or not english:
        return False
    src = _safe_read_dictionaries_source()
    if not src:
        return False

    # If already present (via imported map), don't add.
    try:
        if hanzi in _IDIOMATIC_MAP:
            return False
    except Exception:
        pass

    # Find the _IDIOMATIC_MAP block
    start = src.find('_IDIOMATIC_MAP')
    if start == -1:
        return False
    brace_open = src.find('{', start)
    brace_close = src.find('}', brace_open)
    if brace_open == -1 or brace_close == -1:
        return False

    # Prepare safe line (escape quotes and backslashes)
    key = hanzi.replace('\\', r'\\').replace('"', r'\"')
    val = english.replace('\\', r'\\').replace('"', r'\"')
    new_line = f'    "{key}": "{val}",\n'

    # Insert before closing brace
    new_src = src[:brace_close] + new_line + src[brace_close:]

    try:
        here = os.path.dirname(os.path.abspath(__file__))
        p = os.path.join(here, 'dictionaries.py')
        with io.open(p, 'w', encoding='utf-8') as f:
            f.write(new_src)
        # Also update in-memory map for current process
        try:
            _IDIOMATIC_MAP[key] = val
        except Exception:
            pass
        return True
    except Exception:
        return False


def _is_conversational_candidate(hanzi: str, english: str) -> bool:
    """Heuristics: treat short, everyday phrases as candidates for idiom learning."""
    if not hanzi or not english:
        return False
    s = _normalize_hanzi_variants(hanzi)
    L = len(s)
    if L < 2 or L > 14:
        return False
    # Common conversational signals
    particles = '啦喇呢呀喎㗎噶囉嘅咩吖啩吧啦'  # includes dup for robustness
    if any(ch in s for ch in particles):
        return True
    # If words.hk knows the headword, likely a lexicalized phrase
    try:
        if s in _load_words_hk_set():
            return True
    except Exception:
        pass
    # If the English looks natural (not purely generic tokens)
    toks = [t.strip().lower() for t in re.split(r'[;/]', english) if t.strip()]
    if toks and not all(t in _GENERIC_SENSE_WORDS or len(t) <= 3 for t in toks):
        return True
    return False


def maybe_learn_idiom(hanzi: str, jyutping: Optional[str], english: str) -> bool:
    """Public hook: if phrase looks like a conversational idiom, persist it into _IDIOMATIC_MAP.
    Returns True if we appended to dictionaries.py, else False.
    """
    try:
        if not hanzi or not english:
            return False
        s = _normalize_hanzi_variants(hanzi)
        if not _is_conversational_candidate(s, english):
            return False
        # Don’t overwrite existing precise entries.
        if s in _IDIOMATIC_MAP:
            return False
        return _append_to_idiomatic_map_source(s, english)
    except Exception:
        return False

def _load_cccanto_gloss():
    global _cccanto_gloss
    if isinstance(_cccanto_gloss, dict):
        return _cccanto_gloss
    d = {}
    path = resource_path(_CCCANTO_PATH)
    if not os.path.isfile(path):
        _cccanto_gloss = {}
        return _cccanto_gloss

    with io.open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            # Typical format: <trad>\t<simp>\t<jyutping>\t<english>
            parts = line.split("\t")
            if len(parts) < 4:
                continue
            trad = parts[0].strip()
            english = parts[-1].strip()
            if trad and english and english.upper() != "X":
                # Keep first sense only for brevity
                d[trad] = english.split(";")[0].strip()
    _cccanto_gloss = d
    return d

def _demo_hanzi_to_english():
    global _DEMO_HANZI_TO_EN
    if isinstance(_DEMO_HANZI_TO_EN, dict):
        return _DEMO_HANZI_TO_EN
    m = {}
    try:
        for jp, val in _DEMO_LEXICON.items():
            # Accept either [hanzi, english] or (hanzi, english)
            if isinstance(val, (list, tuple)) and len(val) >= 2:
                hanzi, eng = val[0], val[1]
                if isinstance(hanzi, str) and isinstance(eng, str) and hanzi:
                    m[_normalize_hanzi_variants(hanzi.strip())] = eng.strip()
    except Exception:
        pass
    _DEMO_HANZI_TO_EN = m
    return m



def _normalize_hanzi_variants(s: str) -> str:
    """Normalize Unicode and replace rare variant CJK with common forms."""
    if not s:
        return s
    s = unicodedata.normalize('NFKC', s)
    return ''.join(_VARIANT_TO_STANDARD.get(ch, ch) for ch in s)


# Public helper to expose normalized Hanzi for UI display.
def normalize_hanzi(s: str) -> str:
    """Public helper to expose normalized Hanzi for UI display.
    Keeps variant normalization *outside* of the main display so we can
    show original Cantonese variants while also showing a standard form.
    """
    return _normalize_hanzi_variants(s or "")

# --- Rare / non‑standard Hanzi detection -----------------------------------
def _is_cjk_basic(ch: str) -> bool:
    cp = ord(ch)
    return 0x4E00 <= cp <= 0x9FFF  # CJK Unified Ideographs (Basic)

def _is_cjk_ext_block(ch: str) -> bool:
    cp = ord(ch)
    # CJK extension and compatibility ranges that often include rarer glyphs
    ranges = [
        (0x3400, 0x4DBF),   # Extension A
        (0x20000, 0x2A6DF), # Extension B
        (0x2A700, 0x2B73F), # Extension C
        (0x2B740, 0x2B81F), # Extension D
        (0x2B820, 0x2CEAF), # Extension E
        (0x2CEB0, 0x2EBEF), # Extension F
        (0x30000, 0x3134F), # Extension G
        (0x31350, 0x323AF), # Extension H (part, as of Unicode 15/16)
        (0xF900,  0xFAFF),  # CJK Compatibility Ideographs
        (0x2F800, 0x2FA1F), # CJK Compatibility Ideographs Supplement
    ]
    return any(lo <= cp <= hi for lo, hi in ranges)

def _rare_chars_by_block(text: str) -> list[str]:
    """Return characters that are not in the basic CJK block but fall in extension/compat blocks."""
    rare = []
    for ch in text or "":
        if _is_cjk_basic(ch):
            continue
        if _is_cjk_ext_block(ch):
            rare.append(ch)
    return rare

_CHARCOUNT_CACHE: dict[str, int] | None = None

def _load_char_counts() -> dict[str, int]:
    """Load char -> count from words.hk-like data/charcount.csv if available."""
    global _CHARCOUNT_CACHE
    if isinstance(_CHARCOUNT_CACHE, dict):
        return _CHARCOUNT_CACHE
    counts: dict[str, int] = {}
    try:
        import csv, io, os
        csv_path = resource_path('data/charcount.csv')
        if os.path.exists(csv_path):
            with io.open(csv_path, 'r', encoding='utf-8', errors='replace') as f:
                rdr = csv.reader(f)
                # Accept header or headerless; expect rows like: char,count
                for row in rdr:
                    if not row or len(row) < 2:
                        continue
                    ch = (row[0] or '').strip()
                    try:
                        cnt = int(str(row[1]).strip())
                    except Exception:
                        continue
                    if ch:
                        counts[ch] = cnt
    except Exception:
        counts = {}
    _CHARCOUNT_CACHE = counts
    return counts

def rare_chars(text: str, min_count: int = 20) -> list[str]:
    """Detect rare characters by (a) Unicode block and (b) frequency threshold if available.
    Returns a de-duplicated list preserving original order.
    """
    if not text:
        return []
    seen = set()
    out: list[str] = []

    # Heuristic (a): extension / compatibility blocks
    for ch in _rare_chars_by_block(text):
        if ch not in seen:
            seen.add(ch)
            out.append(ch)

    # Heuristic (b): low frequency in corpus (words.hk charcount.csv)
    counts = _load_char_counts()
    if counts:
        for ch in text:
            # consider han characters only
            name = unicodedata.name(ch, '')
            if 'CJK UNIFIED IDEOGRAPH' not in name and 'CJK COMPATIBILITY IDEOGRAPH' not in name:
                continue
            if counts.get(ch, 0) < min_count:
                if ch not in seen:
                    seen.add(ch)
                    out.append(ch)
    return out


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
_brackets = re.compile(r"\[.*?]\s*")  # strip pinyin in [..]
_slashes = re.compile(r"\s*/\s*")  # split senses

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
    Accepts lines beginning with or containing 'eng:' / 'eng：'. Falls back to
    ASCII-only text when no explicit eng-line is found.
    """
    if not text:
        return ""
    t = text.strip()
    # Prefer explicit 'eng:' line (start of line, case-insensitive)
    m = re.search(r"(?im)^\s*eng[:：]\s*(.+)$", t)
    if m:
        return " ".join(m.group(1).strip().split())
    # If not at the beginning of a line, try anywhere in the blob
    m = re.search(r"(?i)eng[:：]\s*(.+)", t)
    if m:
        return " ".join(m.group(1).strip().split())
    # Fallback: remove obvious yue lines and take ASCII-dominant chunk
    lines = [ln for ln in (ln.strip() for ln in t.splitlines()) if ln and not ln.lower().startswith('yue:')]
    candidate = " ".join(lines)
    ascii_only = ''.join(ch if 32 <= ord(ch) < 127 else ' ' for ch in candidate)
    return " ".join(ascii_only.split())


def _load_words_hk_gloss():
    """Load words.hk export into {hanzi -> english_gloss}.
    Supports two formats:
      (A) Proper CSV with headers (e.g., 'word', 'english', ...)
      (B) Headerless CSV where each row is:
          id, "<hanzi>:<jyutping>", english, variant?, review_status, visibility
    Also detects if the file is actually HTML (download page) and skips it.
    """
    global _WORDS_HK_GLOSS
    if isinstance(_WORDS_HK_GLOSS, dict):
        return _WORDS_HK_GLOSS

    path = resource_path("data/words_hk.csv")
    d = {}

    try:
        with io.open(path, "r", encoding="utf-8", errors="replace") as f:
            rdr = csv.reader(f)
            for row in rdr:
                if not row or len(row) < 2:
                    continue

                # row[1] looks like "百家樂:baak3 gaa1 lok6" or "漢字:jyutping,別名:jyutping"
                field1 = row[1].strip()
                if not field1:
                    continue
                hanzi = field1.split(",")[0].split(":")[0].strip()
                if not hanzi:
                    continue
                hanzi_key = _normalize_hanzi_variants(hanzi)

                # The English lives in the big multi-line blob from row[2:]
                blob = "\n".join(c for c in row[2:] if c)
                if not blob:
                    continue

                # Collect all lines starting with "eng:"
                english_lines = []
                for ln in blob.splitlines():
                    s = ln.strip()
                    if s.lower().startswith("eng:"):
                        english_lines.append(s[4:].strip())

                senses = []
                for line in english_lines:
                    parts = re.split(r'[;/]', line)
                    for p in parts:
                        p = " ".join(p.split())
                        if p:
                            senses.append(p)
                # dedupe while preserving order
                seen = set()
                multi = []
                for x in senses:
                    if x.lower() not in seen:
                        seen.add(x.lower())
                        multi.append(x)

                if multi and multi[0] != "未有內容 NO DATA":
                    d[hanzi_key] = " • " + "\n • ".join(multi)
    except Exception as e:
        # Optional: print for diagnostics
        if os.environ.get("APP_DEBUG"):
            print(f"[gloss_providers] words.hk load error: {e}", file=sys.stderr)

    _WORDS_HK_GLOSS = d
    if os.environ.get("APP_DEBUG"):
        print(f"[gloss_providers] words_hk_gloss_entries = {len(d)}  ({path})", file=sys.stderr)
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
    score += L * 10  # strong preference for longer matches (multi‑char words/phrases)
    if L == 1:
        score -= 8  # penalize single-character matches
        if _is_rare_cjk_char(seg):
            score -= 12  # extra penalty for rare/extensional chars
    g = gloss.lower()
    if g.startswith("variant of ") or g.startswith("old variant of "):
        score -= 6  # downweight variant explanations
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
    if not hanzi:
        return ""
    s = str(hanzi).strip()
    if not s:
        return ""
    # Normalize rare variants to common forms so lookups match
    s = _normalize_hanzi_variants(s)
    if os.environ.get("APP_DEBUG"):
        print(f"[gloss] hanzi={repr(s)}")

    # 1) words.hk exact match
    d = _load_words_hk_gloss()
    if s in d and d[s]:
        return _clean_gloss(d[s])
    cc = _load_cccanto_gloss()
    if s in cc and cc[s]:
        return _clean_gloss(cc[s])

    # 2) Demo lexicon fallback (Hanzi -> English)
    demo = _demo_hanzi_to_english()
    if s in demo and demo[s]:
        return _clean_gloss(demo[s])

    # 3) Longest-prefix fallback against words.hk
    n = len(s)
    for L in range(n, 0, -1):
        sub = s[:L]
        if sub in d and d[sub]:
            return _clean_gloss(d[sub])

    # 4) Longest-prefix fallback against demo lexicon
    for L in range(n, 0, -1):
        sub = s[:L]
        if sub in demo and demo[sub]:
            return _clean_gloss(demo[sub])

    return ""

def segment_and_gloss(hanzi: str) -> str:
    if not hanzi:
        return ""
    s = _normalize_hanzi_variants(hanzi.strip())

    whk = _load_words_hk_gloss()
    cc = _load_cccanto_gloss()
    demo = _demo_hanzi_to_english()
    ced = _load_cedict()

    n = len(s)
    i = 0
    pieces = []
    while i < n:
        best = None
        best_gloss = ""
        # try longest first
        for L in range(min(6, n - i), 0, -1):
            sub = s[i:i+L]
            # priority order: words.hk, CC-Canto, demo, CEDICT
            if sub in whk and whk[sub]:
                best, best_gloss = sub, _clean_gloss(whk[sub]); break
            if sub in cc and cc[sub]:
                best, best_gloss = sub, _clean_gloss(cc[sub]); break
            if sub in demo and demo[sub]:
                best, best_gloss = sub, _clean_gloss(demo[sub]); break
            if sub in ced and ced[sub]:
                best, best_gloss = sub, _clean_gloss(ced[sub]); break
        if best:
            pieces.append(best_gloss or best)
            i += len(best)
        else:
            # unknown char; append as-is and advance
            pieces.append(f"{s[i]}: (no entry)")
            i += 1

    # Join with slashes to indicate composition
    gloss = " / ".join(pieces)
    return " ".join(gloss.split()).strip()

def _get_openai():
    global _client, _warned_no_api
    if _client is None:
        # Accept both standard and project-specific env var names
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            if os.environ.get("APP_DEBUG") and not _warned_no_api:
                print("[openai] No API key found in OPENAI_API_KEY", file=sys.stderr)
                _warned_no_api = True
            return None
        _client = OpenAI(api_key=key)
    return _client

_SYSTEM = (
    "You are a Cantonese→English translator focused on SPOKEN Hong Kong Cantonese. "
    "Prioritise colloquial, conversational usage over literary/written registers. "
    "Translate exactly the provided HANZI (do not add/replace characters). "
    "Use Jyutping only to confirm readings; never let it change the meaning. "
    "Handle sentence-final particles (啦/喇, 呀, 喎, 㗎/噶, 囉, 嘅, 咩, 吖, 啩, 吧) as pragmatic nuance in natural English (e.g., softening, suggestion, obviousness), not literally. "
    "Prefer everyday idioms and phrasing; avoid Mandarinisms and formal diction. "
    "Respect distinctions such as: 夜(je6)=late/night; 熱(jit6)=hot; 地(dei6)=particle; 的(dik1)=structural particle. "
    "Keep named entities as is. If the source is a fragment, translate as a natural fragment. "
    "Output ONE short, idiomatic English sentence (or fragment), neutral tone, no romanisation, no extra commentary."
)


# Deterministic idiomatic templates for common patterns to avoid LLM drift
def _idiomatic_template(hanzi: str, jyutping: Optional[str] = None) -> Optional[str]:
    """Return a deterministic idiomatic translation for common patterns to avoid LLM drift.
    Looks up standardized-Hanzi keys in `_IDIOMATIC_MAP` from dictionaries.py.
    Strategy:
      1) normalize rare variants -> standard forms
      2) exact match against keys, else longest substring match (length >= 2)
    """
    if not hanzi:
        return None
    s = _normalize_hanzi_variants(hanzi)

    # 1) Exact match
    try:
        if s in _IDIOMATIC_MAP:
            val = _IDIOMATIC_MAP.get(s)
            if isinstance(val, str) and val.strip():
                return val.strip()
    except Exception:
        pass

    # 2) Longest substring match (min length 2 to reduce false positives)
    try:
        if _IDIOMATIC_MAP:
            # Sort keys by length descending so the first hit is the longest
            for k in sorted(_IDIOMATIC_MAP.keys(), key=len, reverse=True):
                if len(k) >= 2 and k in s:
                    v = _IDIOMATIC_MAP[k]
                    if isinstance(v, str) and v.strip():
                        return v.strip()
    except Exception:
        pass


    return None

def _needs_enrichment(gloss: str) -> bool:
    """Detect when a gloss is too generic or listy and should be upgraded.
    Uses _GENERIC_SENSE_WORDS (from dictionaries.py) to decide if most items are bland.
    """
    if not gloss:
        if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
            print("[enrich] reason=empty_gloss", file=sys.stderr)
        return True

    g = gloss.strip()
    gl = g.lower()

    if "(no entry)" in gl:
        if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
            print("[enrich] reason=no_entry_placeholder", file=sys.stderr)
        return True

    # Respect explicit do-not-enrich list
    try:
        if gl in _DO_NOT_ENRICH:
            if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
                print("[enrich] reason=do_not_enrich_hit", file=sys.stderr)
            return False
        # exact (case sensitive) as a secondary check
        if g in _DO_NOT_ENRICH:
            if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
                print("[enrich] reason=do_not_enrich_hit_exact", file=sys.stderr)
            return False
    except Exception:
        pass

    # Very short outputs are typically not helpful
    if len(g) < GENERIC_MIN_LENGTH:
        if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
            print(f"[enrich] reason=too_short len={len(g)} < {GENERIC_MIN_LENGTH}", file=sys.stderr)
        return True

    # Literal noise / variant markers
    bad_bits = ("variant", "old variant", "[", "]", "|")
    if any(x in gl for x in bad_bits):
        if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
            print("[enrich] reason=noisy_bits", file=sys.stderr)
        return True

    # Tokenize on slash/semicolon like dictionary senses
    parts = [p.strip().lower() for p in re.split(r"[;/]", g) if p.strip()]
    if not parts:
        if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
            print("[enrich] reason=no_parts", file=sys.stderr)
        return True

    # Compute proportion of generic tokens using dictionaries._GENERIC_SENSE_WORDS
    try:
        generic_hits = sum(1 for p in parts if p in _GENERIC_SENSE_WORDS)
    except Exception:
        generic_hits = 0

    ratio = generic_hits / max(1, len(parts))

    if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
        print(f"[enrich] parts={parts} generic_hits={generic_hits} ratio={ratio:.2f} threshold={GENERIC_GLOSS_THRESHOLD}", file=sys.stderr)

    if ratio >= GENERIC_GLOSS_THRESHOLD:
        if ENRICH_DEBUG or os.environ.get("APP_DEBUG"):
            print("[enrich] reason=ratio_threshold", file=sys.stderr)
        return True

    return False

def llm_enrich_gloss(hanzi: str, jyutping: Optional[str] = None) -> Optional[str]:
    """Return a better, idiomatic English paraphrase via OpenAI, or None if unavailable."""
    client = _get_openai()
    if not client or not hanzi:
        return None
    # Deterministic idiomatic template short-circuit
    tpl = _idiomatic_template(hanzi, jyutping)
    if tpl:
        return tpl
    try:
        user_input = f"HANZI: {hanzi}\nJYUTPING: {jyutping or '(unknown)'}"
        resp = client.responses.create(
            model="gpt-4.1-mini",  # cost-efficient, good quality; or "gpt-4o-mini"
            input=user_input,
            instructions=_SYSTEM,
            max_output_tokens=80,
        )
        text = resp.output_text.strip()
        # one more safety pass: single line, no quotes
        text = " ".join(text.replace('"', '').split())
        # Post-LLM sanity: if the hanzi contains 夜 (late/night) and the LLM wrote "hot",
        # prefer a deterministic template or soften to "late".
        if "夜" in hanzi and re.search(r"\bhot\b", text, flags=re.IGNORECASE):
            tpl2 = _idiomatic_template(hanzi, jyutping)
            if tpl2:
                return tpl2
            text = re.sub(r"\bhot\b", "late", text, flags=re.IGNORECASE)
        # Attempt to persist common conversational phrases into the idiom map
        try:
            maybe_learn_idiom(hanzi, jyutping, text)
        except Exception:
            pass
        return text or None
    except Exception:
        return None

def get_words_hk_examples(hanzi: str, max_n: int = 6):
    """
    Return up to max_n example triplets (zh, jp, en) for a given headword from words.hk data.
    Each entry is (Hanzi sentence, Jyutping sentence, English translation).
    """
    if not hanzi:
        return []

    path = resource_path("data/words_hk.csv")
    if not os.path.isfile(path):
        return []

    triplets = []
    try:
        with io.open(path, "r", encoding="utf-8", errors="replace") as f:
            rdr = csv.reader(f)
            for row in rdr:
                if not row or len(row) < 3:
                    continue
                if hanzi not in row[1]:
                    continue
                blob = "\n".join(c for c in row[2:] if c)
                if not blob:
                    continue

                zh_lines = []
                jp_lines = []
                en_lines = []

                for ln in blob.splitlines():
                    s = ln.strip()
                    if s.lower().startswith("yue:") or s.lower().startswith("粵:"):
                        zh_lines.append(s.split(":", 1)[1].strip())
                    elif s.lower().startswith("jyutping:") or s.lower().startswith("jyu:"):
                        jp_lines.append(s.split(":", 1)[1].strip())
                    elif s.lower().startswith("eng:") or s.lower().startswith("english:"):
                        en_lines.append(s.split(":", 1)[1].strip())

                n = max(len(zh_lines), len(jp_lines), len(en_lines))
                for i in range(n):
                    zh = zh_lines[i] if i < len(zh_lines) else ""
                    jp = jp_lines[i] if i < len(jp_lines) else ""
                    en = en_lines[i] if i < len(en_lines) else ""

                    # 1) Extract inline Jyutping embedded in Hanzi (e.g., "…（jau4 …）" or "(jau4 …)")
                    #    If found, use it as jp and strip from zh.
                    if zh:
                        m = re.search(r"[（(]([A-Za-z0-9\s,;:_\-]+)[)）]", zh)
                        if m and not jp:
                            inline = m.group(1).strip()
                            # Heuristic: treat as Jyutping if it contains tone digits
                            if re.search(r"\b[1-6]\b", inline) or re.search(r"[a-z]{1,3}[1-6]", inline, flags=re.I):
                                jp = inline
                                zh = (zh[:m.start()] + zh[m.end():]).strip()
                                zh = re.sub(r"\s+", " ", zh)

                    # 2) If still no jp, attempt auto-conversion via pycantonese
                    if not jp and zh:
                        try:
                            import pycantonese as pc
                            # characters_to_jyutping returns a list; join tokens with spaces, clauses with comma+space
                            conv = pc.characters_to_jyutping(zh)
                            if isinstance(conv, list):
                                # Flatten nested lists/tuples if any
                                flat = []
                                for item in conv:
                                    if isinstance(item, (list, tuple)):
                                        flat.extend(item)
                                    else:
                                        flat.append(item)
                                jp = " ".join(str(x) for x in flat if x)
                            elif isinstance(conv, str):
                                jp = conv
                            jp = (jp or "").strip()
                        except Exception:
                            pass

                    if zh or jp or en:
                        triplets.append((zh, jp, en))
                    if len(triplets) >= max_n:
                        break
                if len(triplets) >= max_n:
                    break
    except Exception as e:
        if os.environ.get("APP_DEBUG"):
            print(f"[get_words_hk_examples] failed: {e}", file=sys.stderr)

    return triplets

# def test_openai_connection():
#     key = os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_JYUTPING_API_KEY")
#     if os.environ.get("APP_DEBUG"):
#         which = "OPENAI_API_KEY" if os.environ.get("OPENAI_API_KEY") else ("OPENAI_JYUTPING_API_KEY" if os.environ.get("OPENAI_JYUTPING_API_KEY") else "(none)")
#         print(f"[ChatGPT Test] Using env var: {which}")
#     if not key:
#         print("[ChatGPT Test] ❌ Test No API key found in environment.")
#         return
#     try:
#         client = OpenAI(api_key=key)
#         resp = client.responses.create(
#             model="gpt-4.1-mini",
#             input="Respond with the word 'connected' if you are online.",
#             max_output_tokens=32,
#         )
#         text = resp.output_text.strip()
#         if "connected" in text.lower():
#             print("[ChatGPT Test] ✅ Connection successful — ChatGPT responded.")
#         else:
#             print(f"[ChatGPT Test] ⚠️ Unexpected reply: {text}")
#     except Exception as e:
#         print(f"[ChatGPT Test] ❌ Connection failed: {e}")


def best_gloss(hanzi: str, jyutping: Optional[str] = None) -> tuple[str, bool]:
    """
    Compute the best English gloss for given Hanzi (and optional Jyutping),
    returning (gloss, used_llm_flag).
    """
    used_llm = False
    # Debug: surface rare characters to help diagnose odd mappings (e.g., 㓔)
    if os.environ.get('APP_DEBUG') and hanzi:
        rc = rare_chars(hanzi)
        if rc:
            print(f"[debug] rare-chars detected: {rc}", file=sys.stderr)
    if not hanzi:
        return ("", used_llm)

    # 0) Idiomatic shortcut (exact/substring) — run this BEFORE any dictionary fallback.
    tpl_early = _idiomatic_template(hanzi, jyutping)
    if tpl_early:
        if os.environ.get("APP_DEBUG"):
            print("[idiom] early match via _IDIOMATIC_MAP", file=sys.stderr)
        return (tpl_early, used_llm)

    # 1) direct gloss
    gloss = gloss_from_hanzi(hanzi)

    # 2) segmentation fallback if enrichment is needed
    if hanzi and _needs_enrichment(gloss):
        try:
            seg = segment_and_gloss(hanzi)
        except Exception:
            seg = ""
        if seg:
            gloss = seg

    # 2.5) Deterministic idioms to avoid LLM drift
    tpl = _idiomatic_template(hanzi, jyutping)
    if tpl and _needs_enrichment(gloss):
        gloss = tpl

    # 3) LLM enrichment if still in need
    if hanzi and _needs_enrichment(gloss):
        enriched = llm_enrich_gloss(hanzi, jyutping)
        if enriched:
            gloss = enriched
            used_llm = True

    return (gloss or "", used_llm)

if __name__ == "__main__":
    # test_openai_connection()
    # Jyutping test list
    test_jyutping_list = [
        # "nei5 hou2", "m4 goi1", "do1 ze6", "hai6", "m4 hai6",
        # "sik6 zo2 faan6", "jau5", "mou5", "ngo5 oi3 nei5", "hou2 gwaai3",
        # "hou2 coi2", "mou5 so2 wai6", "dak1 laa1", "hou2 laa1",
        # "haau2 saam1", "faai3 di1", "leng3 neoi5", "siu2 siu2", "zau6 laa1",
        "hoi1 sam1", "gam1 jat6 taai3 je6 laa3", "ngo5 dei6 ji4 gaa1 zau2 laa1",
        "hou2 noi6 mou5 gin3 laa3", "sik6 zo2 faan6", "jau5", "mou5",
        "ngo5 oi3 nei5", "hou2 gwaai3", "nei5 ho2 m4 ho2 ji5 bong1 ngo5 aa3?",
        "ting1 jat6 zoi3 gong2 laa1", "ngo5 m4 hai2 uk1 kei2 laa3"
    ]

    try:
        from converter import translate_jyutping_to_candidates
    except Exception:
        translate_jyutping_to_candidates = None
    # from gloss_providers import gloss_from_hanzi

    print("\n=== Testing gloss lookups ===\n")

    for jp in test_jyutping_list:
        hanzi = ""
        if translate_jyutping_to_candidates is not None:
            try:
                res = translate_jyutping_to_candidates(jp, top_n=1)
                if isinstance(res, (list, tuple)):
                    hanzi = res[0] if res else ""
                elif isinstance(res, str):
                    hanzi = res
                else:
                    hanzi = str(res or "")
            except Exception:
                hanzi = ""
        used_llm = False
        # If still empty, skip gloss
        # 1) direct gloss
        gloss = gloss_from_hanzi(hanzi) if hanzi else "(no hanzi)"

        # 2) segmentation fallback if enrichment is needed
        if hanzi and _needs_enrichment(gloss):
            try:
                seg = segment_and_gloss(hanzi)
            except Exception as e:
                seg = ""
                if os.environ.get("APP_DEBUG"):
                    print(f"[debug] segment_and_gloss failed: {e}")
            if seg:
                gloss = seg

        # 2.5) Deterministic idioms to avoid LLM drift
        tpl = _idiomatic_template(hanzi, jp)
        if tpl and _needs_enrichment(gloss):
            gloss = tpl

        # 3) LLM enrichment if still in need
        if hanzi and _needs_enrichment(gloss):
            if os.environ.get("APP_DEBUG"):
                has_key = bool(os.environ.get("OPENAI_API_KEY") or os.environ.get("OPENAI_JYUTPING_API_KEY"))
                print(f"[debug] attempting LLM enrichment; api_key_present={has_key}")
            enriched = llm_enrich_gloss(hanzi, jp)
            if enriched:
                gloss = enriched
                used_llm = True
        # Debug: show if demo lexicon contains the normalized key
        if os.environ.get("APP_DEBUG"):
            try:
                demo_map = _demo_hanzi_to_english()
                print(f"[debug] demo_has_key={normalize_hanzi(hanzi) in demo_map} for key={normalize_hanzi(hanzi)}")
            except Exception:
                pass
        out_meaning = gloss + (" (Used ChatGPT)" if used_llm else "")
        print(f"Jyutping: {jp}\nHanzi: {hanzi or '(none)'}\nMeaning: {out_meaning}\n{'-' * 40}")
