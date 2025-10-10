# -*- coding: utf-8 -*-

import os
import sys

from dotenv import load_dotenv

from PySide6.QtCore import QFile, QIODevice, QCoreApplication
from PySide6.QtUiTools import QUiLoader
from PySide6.QtWidgets import QApplication, QLineEdit, QTextEdit, QPushButton, QMessageBox

from converter import translate_jyutping_to_candidates
from gloss_providers import (gloss_from_hanzi,
                             segment_and_gloss,
                             normalize_hanzi,
                             llm_enrich_gloss,
                             _idiomatic_template)
from utils_path import resource_path

# Load .env variables as early as possible
load_dotenv()

# Help Qt find plugins inside the frozen app on macOS
if getattr(sys, "frozen", False) and sys.platform == "darwin":
    plugins_dir = os.path.abspath(
        os.path.join(os.path.dirname(sys.executable), "..", "Frameworks", "PySide6", "Qt", "plugins")
    )
    QCoreApplication.addLibraryPath(plugins_dir)


class TranslatorApp(object):
    def __init__(self, ui_path):
        # self.app = QApplication(sys.argv)
        self.window = self._load_ui(ui_path)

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

        # English output may be a QTextEdit or QLineEdit named 'english_text'
        self.english_text = self._find_english_widget(self.window)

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
        used_llm = False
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
                    # 2) Primary dictionary/corpus gloss
                    english = gloss_from_hanzi(hanzi) or ""

                    # 3) Fallback: segment and compose
                    if not english:
                        english = segment_and_gloss(hanzi) or ""

                    # 4) Heuristic: decide if we need LLM enrichment
                    try:
                        from gloss_providers import _needs_enrichment as needs_enrichment
                    except Exception:
                        def needs_enrichment(s: str) -> bool:
                            s = (s or "").strip()
                            return (not s) or len(s) < 8 or ("/" in s)

                    if needs_enrichment(english):
                        enriched = llm_enrich_gloss(hanzi, jp)
                        if enriched:
                            english = enriched
                            used_llm = True
            except Exception as e:
                if os.environ.get("APP_DEBUG"):
                    print(f"[app] gloss lookup failed: {e}")
                english = ""

        if used_llm and english:
            english = f"{english} (Used ChatGPT)"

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
        if self.clear_button is not None:
            self.clear_button.setEnabled(bool(text.strip()))

    def run(self):
        self.window.show()
        app = QApplication.instance()
        return app.exec() if app is not None else 0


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
