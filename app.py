# -*- coding: utf-8 -*-

import os
import re
import sys

from PySide6.QtCore import Qt, QFile, QIODevice, QCoreApplication
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QApplication, QLineEdit, QTextEdit, QPushButton, QMessageBox

from converter import translate_jyutping_to_candidates
from gloss_providers import (gloss_from_hanzi,
                             segment_and_gloss,
                             normalize_hanzi,
                             _idiomatic_template,
                             get_words_hk_examples)
from canto_explain import analyze, Options
from utils_path import resource_path

# Load .env variables as early as possible

# Help Qt find plugins inside the frozen app on macOS
if getattr(sys, "frozen", False) and sys.platform == "darwin":
    plugins_dir = os.path.abspath(
        os.path.join(os.path.dirname(sys.executable), "..", "Frameworks", "PySide6", "Qt", "plugins")
    )
    QCoreApplication.addLibraryPath(plugins_dir)

def _split_senses_examples(meanings: list[str], max_senses: int = 6):
    """
    Split meanings into concise senses vs. example sentences.
    Heuristic: examples end with an English sentence terminator (., !, ?).
    Any leading bullet '•' is stripped before testing.
    """
    senses, examples = [], []
    if not meanings:
        return senses, examples

    term_re = re.compile(r'[.!?]\s*$')

    # normalize bullets and whitespace
    for m in meanings:
        s = (m or "").strip()
        if s.startswith("•"):
            s = s.lstrip("•").strip()
        if not s:
            continue

        # Example if ends with . ! ? and not a basic infinitive sense like 'to eat'
        if term_re.search(s) and not s.lower().startswith("to "):
            examples.append(s)
        else:
            senses.append(s)

    # dedupe (preserve order)
    def _dedup(seq):
        seen = set(); out = []
        for x in seq:
            k = x.lower()
            if k not in seen:
                seen.add(k); out.append(x)
        return out

    senses   = _dedup(senses)[:max_senses]
    examples = _dedup(examples)
    return senses, examples

class TranslatorApp(object):
    def __init__(self, ui_path):
        # self.app = QApplication(sys.argv)
        self.window = self._load_ui(ui_path)
        self._last_examples = []
        # English output may be a QTextEdit or QLineEdit named 'english_text'
        self.english_text = self._find_english_widget(self.window)
        self.usage_button = self.window.findChild(QPushButton, "usage_button")
        if self.usage_button:
            self.usage_button.clicked.connect(self.on_usage_clicked)

        # Grab widgets by objectName defined in Qt Designer
        self.jyutping_text = self.window.findChild(QLineEdit, "jyutping_text")
        self.canto_text = self.window.findChild(QLineEdit, "canto_text")
        if self.canto_text is not None:
            self.canto_text.setReadOnly(True)
        self.clear_button = self.window.findChild(QPushButton, "clear_button")

        # Enable/disable Clear and trigger translate on Enter/Return
        if self.clear_button is not None:
            self.clear_button.clicked.connect(self.on_clear_clicked)
            self.clear_button.setEnabled(False)
        if self.jyutping_text is not None:
            self.jyutping_text.textChanged.connect(self.on_jyutping_text_changed)
            self.jyutping_text.returnPressed.connect(self.translate_text)

    def _find_english_widget(self, window):
        w = window.findChild(QTextEdit, "english_text")
        if w is None:
            w = window.findChild(QLineEdit, "english_text")
        return w

    def _set_widget_text(self, w, text: str):
        if w is None:
            return
        if hasattr(w, "setPlainText"):  # QTextEdit
            w.setPlainText(text or "")
        elif hasattr(w, "setText"):  # QLineEdit
            w.setText(text or "")

    def _load_ui(self, ui_abs_path: str):
        if not os.path.isabs(ui_abs_path):
            ui_abs_path = resource_path(ui_abs_path)

        if not os.path.exists(ui_abs_path):
            raise RuntimeError(f"UI file not found at: {ui_abs_path}")
        if os.path.getsize(ui_abs_path) == 0:
            raise RuntimeError(f"UI file is empty at: {ui_abs_path}")

        if os.environ.get("APP_DEBUG"):
            print(f"[app] Loading UI from: {ui_abs_path}")

        file = QFile(ui_abs_path)
        if not file.open(QIODevice.ReadOnly):
            raise RuntimeError(f"Unable to open UI file for reading: {ui_abs_path}")
        try:
            loader = QUiLoader()
            window = loader.load(file)
        finally:
            file.close()
        if window is None:
            raise RuntimeError(f"QUiLoader.load returned None for: {ui_abs_path}")
        return window

    def translate_text(self):
        if self.jyutping_text is None:
            return

        jp = (self.jyutping_text.text() or "").strip()
        if not jp:
            if self.canto_text is not None:
                self.canto_text.setText("")
            self._set_widget_text(self.english_text, "")
            return

        # jyutping -> hanzi candidates
        candidates = translate_jyutping_to_candidates(jp, top_n=5)
        hanzi = ""
        if candidates:
            # if list/tuple, take best
            hanzi = candidates[0] if isinstance(candidates, (list, tuple)) else candidates

        display_hanzi = hanzi or ""
        try:
            std_hanzi = normalize_hanzi(display_hanzi)
        except Exception:
            std_hanzi = display_hanzi
        if std_hanzi and std_hanzi != display_hanzi:
            display_hanzi = f"{display_hanzi} ({std_hanzi})"
        if self.canto_text is not None:
            self.canto_text.setText(display_hanzi)

        # hanzi -> english
        english = ""
        if hanzi:
            try:
                # 1) Idiomatic map first (deterministic, no LLM)
                try:
                    idiom = _idiomatic_template(hanzi, jp)
                except Exception:
                    idiom = None
                if idiom:
                    english = idiom
                else:
                    # 2) Cantonese-first meanings via canto_explain
                    try:
                        ce_result = analyze(hanzi, Options(include_examples=False))
                        meanings = getattr(ce_result, "meanings", []) or []

                        # normalize to list of strings before splitting
                        if isinstance(meanings, str):
                            meanings = [x for x in meanings.split("\n") if x.strip()]
                        else:
                            meanings = [str(x).strip() for x in meanings if str(x).strip()]

                        if meanings:
                            senses, examples = _split_senses_examples(meanings, max_senses=6)
                            print("[debug] meanings count:", len(meanings))
                            print("[debug] senses:", senses)
                            print("[debug] examples:", examples)
                            # If senses are only placeholders like "喺: (no entry)", drop them and fall back.
                            only_placeholders = bool(senses) and all("(no entry)" in s.lower() for s in senses)
                            if only_placeholders:
                                if os.environ.get("APP_DEBUG"):
                                    print("[debug] dropping placeholder senses; will fallback")
                                self._last_examples = []
                                english = ""
                            else:
                                self._last_examples = examples
                                english = "\n".join(f"• {s}" for s in senses)
                        else:
                            self._last_examples = []
                    except Exception as ce_err:
                        if os.environ.get("APP_DEBUG"):
                            print(f"[app] canto_explain analyze failed: {ce_err}")

                    # 3) Fallback: segment and compose (local)
                    if not english:
                        english = gloss_from_hanzi(hanzi) or ""
                        if not english:
                            english = segment_and_gloss(hanzi) or ""

                    # Post-process fallback output: split examples out if we have multi-line glosses
                    # Post-process fallback output: split examples out if we have multi-line glosses
                if english and not getattr(self, "_last_examples", None):
                    # Split on both newlines and bullets
                    raw_parts = re.split(r"[•\n]+", str(english))
                    lines = [ln.strip() for ln in raw_parts if ln.strip()]
                    if lines:
                        senses_fb, examples_fb = _split_senses_examples(lines, max_senses=6)
                        if os.environ.get("APP_DEBUG"):
                            print("[debug] (post-fallback) senses:", senses_fb)
                            print("[debug] (post-fallback) examples:", examples_fb)
                        self._last_examples = examples_fb
                        english = "\n".join(f"• {s}" for s in senses_fb)

                # If we still don't have per-example triplets, try words.hk examples
                if hanzi and not self._last_examples:
                    try:
                        trip = get_words_hk_examples(hanzi, max_n=6)
                        if os.environ.get("APP_DEBUG"):
                            print("[debug] words.hk triplets:", trip)
                        if trip:
                            self._last_examples = trip
                    except Exception as ex:
                        if os.environ.get("APP_DEBUG"):
                            print("[app] get_words_hk_examples failed:", ex)

            except Exception as e:
                if os.environ.get("APP_DEBUG"):
                    print(f"[app] gloss lookup failed: {e}")
                english = ""

        if not getattr(self, "_last_examples", None):
            self._last_examples = []

        # Prefer words.hk triplets (Hanzi, Jyutping, English) when available
        try:
            # from gloss_providers import get_words_hk_examples
            if hanzi:
                trip = get_words_hk_examples(hanzi, max_n=6)
                if trip:
                    # Override examples with triplets so the dialog can render per-entry zh/jp/en
                    self._last_examples = trip
                    if os.environ.get("APP_DEBUG"):
                        print("[debug] using words.hk triplets:", trip)
        except Exception as ex:
            if os.environ.get("APP_DEBUG"):
                print("[app] get_words_hk_examples unavailable or failed:", ex)
        self._set_widget_text(self.english_text, english or "(no English meaning found)")


    def on_clear_clicked(self):
        if self.jyutping_text is not None:
            self.jyutping_text.clear()
        if self.canto_text is not None:
            self.canto_text.clear()
        self._set_widget_text(self.english_text, "")
        if self.clear_button is not None:
            self.clear_button.setEnabled(False)

    def on_jyutping_text_changed(self, text):
        # If you’re keeping the physical clear_button:
        if self.clear_button is not None:
            self.clear_button.setEnabled(bool(text.strip()))

        # NEW: when the line edit is cleared (including via the built-in ✕),
        # also clear the Hanzi and English fields.
        if not (text or "").strip():
            if self.canto_text is not None:
                self.canto_text.clear()
            self._set_widget_text(self.english_text, "")

    def run(self):
        self.window.show()
        app = QApplication.instance()
        return app.exec() if app is not None else 0

    def on_usage_clicked(self):
        examples = getattr(self, "_last_examples", []) or []
        if not examples:
            QMessageBox.information(self.window, "Usage", "No usage examples available.")
            return
        hanzi = self.canto_text.text() if self.canto_text else ""
        jyutping = self.jyutping_text.text() if self.jyutping_text else ""
        header = f"{hanzi} ({jyutping})"
        lines = [header, ""]
        # If examples are triplets (zh, jp, en), render each as a 3-line entry.
        rendered = False
        for e in (self._last_examples or [])[:6]:
            if isinstance(e, (tuple, list)) and len(e) >= 3:
                zh = (e[0] or hanzi).strip()
                jp = (e[1] or jyutping).strip()
                en = (e[2] or "").strip()
                if zh or jp or en:
                    lines.append(f"• {zh}")
                    if jp:
                        lines.append(f"  ({jp})")
                    if en:
                        lines.append(f"  {en}")
                    lines.append("")
                    rendered = True

        # If no triplets, fall back to English-only bullets (keep at most 6)
        if not rendered:
            for e in (self._last_examples or [])[:6]:
                lines.append(f"• {str(e)}")

        text = "\n".join(lines).rstrip()
        msg = QMessageBox(self.window)
        msg.setWindowTitle("Usage examples")
        # Make the text selectable so users can copy examples
        msg.setTextInteractionFlags(msg.textInteractionFlags() | Qt.TextSelectableByMouse)
        msg.setIcon(QMessageBox.Information)
        msg.setText(text)
        msg.exec()


if __name__ == "__main__":
    qt_app = QApplication(sys.argv)
    try:
        ui_file_path = resource_path("form.ui")
        if os.environ.get("APP_DEBUG"):
            print(f"[main] Resolved form.ui to: {ui_file_path}")
        t = TranslatorApp(ui_file_path)
        t.window.show()
    except Exception as e:
        try:
            QMessageBox.critical(None, "Startup error", str(e))
        except Exception:
            pass
        raise
    sys.exit(qt_app.exec())
