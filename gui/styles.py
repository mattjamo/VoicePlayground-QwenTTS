
DARK_THEME = """
QWidget {
    background-color: #1e1e1e;
    color: #ffffff;
    font-family: 'Segoe UI', sans-serif;
    font-size: 14px;
}

QGroupBox {
    border: 1px solid #3e3e3e;
    border-radius: 6px;
    margin-top: 1.5em;
    padding-top: 10px;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top center;
    padding: 0 5px;
    color: #aaaaaa;
}

QPushButton {
    background-color: #3a3a3a;
    border: 1px solid #555555;
    border-radius: 4px;
    padding: 6px 12px;
}

QPushButton:hover {
    background-color: #4a4a4a;
}

QPushButton:pressed {
    background-color: #2a2a2a;
}

QPushButton#PrimaryButton {
    background-color: #007acc;
    border: 1px solid #005c99;
}

QPushButton#PrimaryButton:hover {
    background-color: #008ae6;
}

QPushButton#PrimaryButton:pressed {
    background-color: #006bb3;
}

QPushButton#DestructiveButton {
    background-color: #cc3333;
    border: 1px solid #992626;
}

QPushButton#DestructiveButton:hover {
    background-color: #e64d4d;
}

QLineEdit, QTextEdit, QPlainTextEdit, QComboBox {
    background-color: #2d2d2d;
    border: 1px solid #3e3e3e;
    border-radius: 4px;
    padding: 4px;
    color: #ffffff;
}

QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus, QComboBox:focus {
    border: 1px solid #007acc;
}

QProgressBar {
    border: 1px solid #3e3e3e;
    border-radius: 4px;
    text-align: center;
}

QProgressBar::chunk {
    background-color: #007acc;
}

QLabel#HeaderLabel {
    font-size: 18px;
    font-weight: bold;
    color: #ffffff;
}
"""
