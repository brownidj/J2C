# -*- coding: utf-8 -*-
"""
Reverse lookup for Jyutping -> Cantonese characters using open data.

Strategy:
1) Exact phrase match against RIME jyut6ping3.dict.yaml (downloaded & cached).
2) Fallback: token-wise assembly using first candidate per syllable from RIME.
3) Fallback: your local demo lexicon (_DEMO_LEXICON) if present.
"""

import io
import os
import urllib.request
from typing import List
import csv
import math
from functools import lru_cache
from collections import Counter
import re

# Optional pycantonese import
try:
    import pycantonese as _pc
except Exception:
    _pc = None

# Keep your demo lexicon as last-resort fallback
try:
    from dictionaries import _DEMO_LEXICON
except Exception:
    _DEMO_LEXICON = {}

# Variant normalization map (moved to dictionaries.py); provide small fallback
try:
    from dictionaries import _VARIANT_TO_STANDARD
except Exception:
    _VARIANT_TO_STANDARD = {
        "㝾": "咗",
        "㖝": "未",
        "㗎": "呀",   # conservative fallback; real mapping may differ
    }

_RIME_JYUT_URL = "https://raw.githubusercontent.com/rime/rime-cantonese/main/jyut6ping3.dict.yaml"
_RIME_JYUT_URL_BUILD = "https://raw.githubusercontent.com/rime/rime-cantonese/main/build/jyut6ping3.dict.yaml"
# Fallback to the built (flattened) table which contains explicit entries without import_tables
_RIME_CACHE_DIR = os.path.join(os.path.expanduser("~"), ".jyut2han")
_RIME_CACHE_PATH = os.path.join(_RIME_CACHE_DIR, "jyut6ping3.tsv")

_rime_map = None  # lazy-loaded: maps normalized jyutping -> list of hanzi strings


def normalize_jyutping(text: str) -> str:
    """Basic cleanup: collapse whitespace; lower-case; standardize spaces."""
    if text is None:
        return ""
    lowered = text.strip().lower()
    tokens = lowered.split()
    return " ".join(tokens)


# --- Jyutping sanitizer and variant normalization helpers ---
_JP_KEEP_RE = re.compile(r"[^a-z0-9\s]")

def _sanitize_jp_for_lookup(s: str) -> str:
    """
    Lowercase, strip, remove punctuation (keep a-z, 0-9 tones and spaces), collapse spaces.
    """
    if not s:
        return ""
    s = s.lower().strip()
    s = _JP_KEEP_RE.sub(" ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s

def _normalize_variants(hz: str) -> str:
    if not hz:
        return hz
    return "".join(_VARIANT_TO_STANDARD.get(ch, ch) for ch in hz)

# Ultra-common phrase overrides (keep tiny to avoid hard-coding too much)
_PHRASE_JP2HZ = {
    "sik6 zo2 mei6 aa3": "食咗未呀",
    "nei5 sik6 zo2 faan6 mei6 aa3": "你食咗飯未呀",
}

# High-frequency character bias for per-syllable assembly
_HIGH_FREQ_CHAR = {
    "sik6": ["食"],
    "zo2":  ["咗", "佐"],
    "mei6": ["未"],
    "aa3":  ["呀", "吖"],
    "aa1":  ["呀", "吖"],
    "aa4":  ["呀", "吖"],
}

def _best_candidate_for_token(t: str, rmap: dict) -> str | None:
    """
    Choose the most plausible Hanzi for a single Jyutping syllable token,
    preferring high-frequency biases when available.
    """
    # Known per-syllable options from RIME
    options = rmap.get(t) if rmap else None
    if options:
        # bias toward preferred characters if present
        prefs = _HIGH_FREQ_CHAR.get(t, [])
        for pref in prefs:
            for cand in options:
                if cand and pref in cand:
                    return cand
        return options[0]

    # Fallback to demo lexicon
    if t in _DEMO_LEXICON:
        return _DEMO_LEXICON[t][0]

    # Very common particles not always in per-syllable lists
    if t in ("aa3", "aa1", "aa4"):
        return "呀"
    return None


def _ensure_cache_dir() -> None:
    try:
        if not os.path.isdir(_RIME_CACHE_DIR):
            os.makedirs(_RIME_CACHE_DIR)
    except Exception:
        # If we cannot create cache dir, simply proceed without caching.
        pass


def _write_cache_from_yaml_text(raw_yaml: str) -> None:
    lines = []
    header_ended = False
    for line in raw_yaml.splitlines():
        if not header_ended:
            if line.strip() == "...":
                header_ended = True
            continue
        lines.append(line)
    data = "\n".join(lines)
    try:
        _ensure_cache_dir()
        with io.open(_RIME_CACHE_PATH, "w", encoding="utf-8") as f:
            f.write(data)
    except Exception as e:
        print("[jyut2han] Failed to write cache:", e)


def refresh_rime_cache_from_web(timeout: int = 20) -> bool:
    """Force download from the RIME repo and write cache. Returns True on success."""
    try:
        with urllib.request.urlopen(_RIME_JYUT_URL, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
        _write_cache_from_yaml_text(raw)
        # quick check: does the cache contain any entries?
        ok = False
        try:
            with io.open(_RIME_CACHE_PATH, "r", encoding="utf-8") as f:
                txt = f.read()
            ok = ("\t" in txt)
        except Exception:
            ok = False
        if not ok:
            # try built file (flattened entries)
            with urllib.request.urlopen(_RIME_JYUT_URL_BUILD, timeout=timeout) as resp:
                raw_b = resp.read().decode("utf-8", errors="replace")
            _write_cache_from_yaml_text(raw_b)
        return True
    except Exception as e:
        print("[jyut2han] Download failed:", e)
        return False


def refresh_rime_cache_from_file(yaml_path: str) -> bool:
    """Build cache from a local jyut6ping3.dict.yaml file. Returns True on success."""
    try:
        with io.open(yaml_path, "r", encoding="utf-8") as f:
            raw = f.read()
        _write_cache_from_yaml_text(raw)
        # verify we actually have entries (tab-separated lines)
        try:
            with io.open(_RIME_CACHE_PATH, "r", encoding="utf-8") as f:
                txt = f.read()
            if "\t" not in txt:
                print(
                    "[jyut2han] The provided YAML appears to be a meta file with import_tables and no entries. Use --refresh or provide the BUILT dict.")
        except Exception:
            pass
        return True
    except Exception as e:
        print("[jyut2han] Failed to build cache from file:", e)
        return False


def refresh_rime_cache_from_dir(dir_path: str) -> bool:
    """Build cache from a directory containing component dict YAMLs.
    Returns True on success (>=1 tabbed line written)."""
    try:
        wanted = [
            "jyut6ping3.chars.dict.yaml",
            "jyut6ping3.words.dict.yaml",
            "jyut6ping3.phrase.dict.yaml",
            "jyut6ping3.lettered.dict.yaml",
            "jyut6ping3.maps.dict.yaml",
        ]
        collected = []
        for name in wanted:
            path = os.path.join(dir_path, name)
            if not os.path.isfile(path):
                continue
            with io.open(path, "r", encoding="utf-8") as f:
                raw = f.read()
            # strip YAML header to payload
            lines = []
            header_ended = False
            for line in raw.splitlines():
                if not header_ended:
                    if line.strip() == "...":
                        header_ended = True
                    continue
                # keep only tabbed entries
                if "\t" in line:
                    lines.append(line)
            if lines:
                collected.append("\n".join(lines))
        payload = "\n".join(collected)
        if payload.strip():
            _ensure_cache_dir()
            with io.open(_RIME_CACHE_PATH, "w", encoding="utf-8") as f:
                f.write(payload)
            return True
        return False
    except Exception as e:
        print("[jyut2han] Failed to build cache from dir:", e)
        return False


def _load_rime_map() -> dict:
    """
    Load/refresh the reverse map from RIME jyut6ping3.dict.yaml.
    Returns a dict: jyutping (space-separated, lowercase) -> [hanzi1, hanzi2, ...]
    """
    global _rime_map
    if _rime_map is not None:
        return _rime_map

    data = None

    # 1) Try cached TSV (wordlist-only) first
    try:
        if os.path.isfile(_RIME_CACHE_PATH):
            with io.open(_RIME_CACHE_PATH, "r", encoding="utf-8") as f:
                data = f.read()
    except Exception:
        data = None

    # 2) If no cache, download and extract the word list from the YAML
    if data is None:
        try:
            _ensure_cache_dir()
            with urllib.request.urlopen(_RIME_JYUT_URL, timeout=10) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            # RIME dict: YAML header ends with a line containing only '...'
            lines = []
            header_ended = False
            for line in raw.splitlines():
                if not header_ended:
                    if line.strip() == "...":
                        header_ended = True
                    continue
                lines.append(line)
            data = "\n".join(lines)
            # Save stripped word list to cache
            try:
                with io.open(_RIME_CACHE_PATH, "w", encoding="utf-8") as f:
                    f.write(data)
            except Exception:
                pass
        except Exception as e:
            print("[jyut2han] Auto-download failed:", e)
            data = None  # stay graceful when offline

    # If the stripped word list seems empty (likely a meta dict with import_tables), try the built URL once
    if (data is None) or ("\t" not in data):
        try:
            with urllib.request.urlopen(_RIME_JYUT_URL_BUILD, timeout=10) as resp:
                raw_b = resp.read().decode("utf-8", errors="replace")
            # strip header to word list
            lines_b = []
            header_ended_b = False
            for line in raw_b.splitlines():
                if not header_ended_b:
                    if line.strip() == "...":
                        header_ended_b = True
                    continue
                lines_b.append(line)
            data_b = "\n".join(lines_b)
            if "\t" in data_b:
                data = data_b
                try:
                    with io.open(_RIME_CACHE_PATH, "w", encoding="utf-8") as f:
                        f.write(data_b)
                except Exception:
                    pass
        except Exception as e:
            print("[jyut2han] Fallback to built dict failed:", e)

    # 3) Build reverse map
    mapping = {}
    if data is not None:
        for line in data.splitlines():
            if not line or line.lstrip().startswith("#"):
                continue
            # Typical format: HANZI<TAB>jyutping [<TAB>weight]
            parts = line.split("\t")
            if len(parts) < 2:
                continue
            hanzi = parts[0].strip()
            jp = parts[1].strip().lower()
            jp = " ".join(jp.split())  # normalize spaces
            if jp:
                mapping.setdefault(jp, []).append(hanzi)

    _rime_map = mapping
    return _rime_map


# --- Helper: words.hk vocab loader ---
@lru_cache(maxsize=1)
def _words_hk_vocab() -> set[str]:
    """
    Load a set of Hanzi strings that appear in words.hk (CC-Canto) CSV.
    We expect a CSV named 'words_hk.csv' in a nearby data directory.
    """
    paths_to_try = [
        os.path.join(os.path.dirname(__file__), "data", "words_hk.csv"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "words_hk.csv"),
        os.path.join(os.getcwd(), "data", "words_hk.csv"),
    ]
    for p in paths_to_try:
        if os.path.exists(p) and os.path.isfile(p):
            vocab: set[str] = set()
            try:
                with open(p, "r", encoding="utf-8") as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if not row:
                            continue
                        han = (row[0] or "").strip()
                        # skip header if present
                        if han and han != "hanzi":
                            vocab.add(han)
                return vocab
            except Exception:
                continue
    return set()

# --- Helper: HKCanCor spoken frequency loader ---
@lru_cache(maxsize=1)
def _spoken_freq_counter() -> Counter:
    """
    Build a frequency counter of Hanzi tokens from HKCanCor (pycantonese),
    used to re-rank JP→Hanzi candidates toward spoken Cantonese.
    If pycantonese or the corpus is unavailable, returns an empty Counter.
    """
    if _pc is None:
        return Counter()
    try:
        corpus = _pc.hkcancor()
    except Exception:
        return Counter()
    cnt: Counter = Counter()
    try:
        for sent in corpus.sents():
            for token in sent:
                tok = str(token).strip()
                if tok:
                    cnt[tok] += 1
    except Exception:
        try:
            for utt in corpus.utterances():
                txt = getattr(utt, "transcript_text", "") or ""
                for ch in txt:
                    if ch.strip():
                        cnt[ch] += 1
        except Exception:
            return Counter()
    return cnt


def _segment_with_rime(jp: str, rmap: dict) -> str:
    """Greedy longest-match segmentation using RIME map.
    Returns a single Hanzi string if every span is matched; else empty string.
    """
    tokens = jp.split()
    n = len(tokens)
    i = 0
    out = []
    while i < n:
        matched = False
        # Try longest window first, then shorten
        for w in range(n - i, 0, -1):
            phrase = " ".join(tokens[i:i + w])
            if phrase in rmap:
                out.append(rmap[phrase][0])  # take the first candidate for now
                i += w
                matched = True
                break
        if not matched:
            return ""  # give up if any span is unknown
    return "".join(out)


def translate_jyutping_to_candidates(jyutping: str, top_n: int = 5) -> List[str]:
    norm = _sanitize_jp_for_lookup(normalize_jyutping(jyutping))
    if not norm:
        return []

    # 0) Tiny phrase override for extremely common greetings
    if norm in _PHRASE_JP2HZ:
        return [_normalize_variants(_PHRASE_JP2HZ[norm])]

    candidates: List[str] = []

    # 1) Exact phrase match from RIME (no bundled lexicon needed)
    try:
        rmap = _load_rime_map()
        if norm in rmap:
            candidates.extend(rmap.get(norm, []))
        # 1b) Greedy longest-match segmentation using RIME entries
        seg = _segment_with_rime(norm, rmap)
        if seg:
            candidates.append(seg)
    except Exception:
        # Ignore loading/parse errors and try fallbacks
        rmap = {}

    # 2) Fallback to your local demo lexicon (if present)
    if not candidates and norm in _DEMO_LEXICON:
        candidates.extend(_DEMO_LEXICON[norm])

    # 3) Naive token-wise fallback (after segmentation attempt): try per-syllable from RIME, else demo
    if not candidates:
        tokens = norm.split()
        pieces = []
        for t in tokens:
            got = _best_candidate_for_token(t, rmap)
            if got:
                pieces.append(got)
            # else: silently skip unknown token; do not emit debug markers
        joined = "".join(pieces)
        if joined:
            candidates.append(joined)

    # Normalize rare variants to standard forms
    if candidates:
        candidates = [_normalize_variants(h) for h in candidates if h]

    # De-duplicate while preserving order
    seen: set[str] = set()
    deduped: List[str] = []
    for h in candidates:
        if h not in seen:
            seen.add(h)
            deduped.append(h)
    candidates = deduped

    # --- Spoken-Cantonese re-ranking (words.hk + HKCanCor) ---
    vocab = set()
    spoken_freq = Counter()

    try:
        vocab = _words_hk_vocab()
    except Exception:
        pass

    # Opt-in: only load spoken frequency if explicitly requested
    use_spoken = os.environ.get("APP_USE_SPOKEN_FREQ") == "1"
    if use_spoken:
        try:
            spoken_freq = _spoken_freq_counter()
        except Exception:
            spoken_freq = Counter()

    scored: list[tuple[str, float]] = []
    for idx, h in enumerate(candidates):
        # baseline favors earlier candidates from RIME exact / segmentation
        base = max(0, (len(candidates) - idx))
        boost_vocab = 10.0 if h in vocab else 0.0
        boost_spoken = 0.0
        if spoken_freq:
            f = spoken_freq.get(h, 0)
            if f > 0:
                boost_spoken = 2.0 * math.log1p(f)
        score = base + boost_vocab + boost_spoken
        scored.append((h, score))

    scored.sort(key=lambda t: t[1], reverse=True)
    return [h for (h, _s) in scored][:top_n]


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Jyutping→Hanzi cache tools")
    parser.add_argument("--refresh", action="store_true", help="Force download cache from web")
    parser.add_argument("--from-file", dest="from_file", help="Build cache from local jyut6ping3.dict.yaml")
    parser.add_argument("--from-dir", dest="from_dir",
                        help="Build cache by merging component dict YAMLs in a directory")
    args = parser.parse_args()

    print("Cache file:", _RIME_CACHE_PATH)
    print("Exists:", os.path.exists(_RIME_CACHE_PATH))

    if args.from_file:
        ok = refresh_rime_cache_from_file(args.from_file)
        print("Built from file:", ok)

    if args.refresh:
        ok = refresh_rime_cache_from_web()
        print("Refreshed from web:", ok)

    if args.from_dir:
        ok = refresh_rime_cache_from_dir(args.from_dir)
        print("Built from dir:", ok)

    rmap = _load_rime_map()
    print("Entries loaded:", len(rmap))
    # Show a couple of sample keys if available
    try:
        sample = list(rmap.items())[:5]
        for k, v in sample:
            print(k, "→", v[:3])
    except Exception:
        pass
    if len(rmap) == 0:
        print(
            "[jyut2han] 0 entries loaded. This usually means you fed a meta YAML. Try:\n  - python3 converter.py --refresh\n  - or pass the BUILT file: converter.py --from-file ~/.jyut2han/tmp/jyut6ping3.dict.yaml (built version)")
