# -*- coding: utf-8 -*-

import sys
from PySide6.QtCore import QFile
from PySide6.QtWidgets import QApplication
from PySide6.QtUiTools import QUiLoader
from dictionaries import _DEMO_LEXICON
from converter import translate_jyutping_to_candidates

class TranslatorApp(object):
    def __init__(self, ui_path):
        self.app = QApplication(sys.argv)
        self.window = self._load_ui(ui_path)

        # Grab widgets by objectName defined in Qt Designer
        self.jyutping_text = self.window.findChild(type(self.window), "jyutping_text")
        self.canto_text = self.window.findChild(type(self.window), "canto_text")
        if self.canto_text is not None:
            self.canto_text.setReadOnly(True)
        self.translate_button = self.window.findChild(type(self.window), "translate_button")
        self.clear_button = self.window.findChild(type(self.window), "clear_button")

        # In some Designer setups, findChild needs the actual widget classes:
        # from PySide6.QtWidgets import QLineEdit, QPushButton
        # self.jyutping_text = self.window.findChild(QLineEdit, "jyutping_text")
        # self.canto_text = self.window.findChild(QLineEdit, "canto_text")
        # self.translate_button = self.window.findChild(QPushButton, "translate_button")

        if self.translate_button is not None:
            self.translate_button.clicked.connect(self.on_translate_clicked)
        if self.clear_button is not None:
            self.clear_button.clicked.connect(self.on_clear_clicked)
            self.clear_button.setEnabled(False)
        if self.jyutping_text is not None:
            self.jyutping_text.textChanged.connect(self.on_jyutping_text_changed)

    def _load_ui(self, path):
        loader = QUiLoader()
        ui_file = QFile(path)
        ui_file.open(QFile.ReadOnly)
        try:
            window = loader.load(ui_file)
            return window
        finally:
            ui_file.close()

    def on_translate_clicked(self):
        if self.jyutping_text is None or self.canto_text is None:
            return
        source = self.jyutping_text.text()
        candidates = translate_jyutping_to_candidates(source, top_n=5)
        if candidates:
            # Show the best candidate in the line edit.
            self.canto_text.setText(candidates[0])
            # If you want to surface alternates later, you can show a popup or dropdown.
        else:
            self.canto_text.setText("")

    def on_clear_clicked(self):
        if self.jyutping_text is not None:
            self.jyutping_text.clear()
        if self.canto_text is not None:
            self.canto_text.clear()
        if self.clear_button is not None:
            self.clear_button.setEnabled(False)

    def on_jyutping_text_changed(self, text):
        if self.clear_button is not None:
            self.clear_button.setEnabled(bool(text.strip()))

    def run(self):
        self.window.show()
        return self.app.exec()

if __name__ == "__main__":
    ui_file_path = "form.ui"
    app = TranslatorApp(ui_file_path)
    sys.exit(app.run())