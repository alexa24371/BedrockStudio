
APP_STYLE = """
QMainWindow {
    background-color: #0f172a;
    color: #f8fafc;
}

QWidget {
    color: #e2e8f0;
    font-size: 10pt;
}

QDockWidget {
    font-weight: bold;
}

QDockWidget::title {
    background: #1e293b;
    padding: 8px;
}

QPushButton {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 5px;
    padding: 8px;
}

QPushButton:hover {
    background-color: #334155;
}

QLabel {
    color: #e2e8f0;
}

QMenuBar {
    background-color: #1e293b;
}

QMenuBar::item:selected {
    background-color: #334155;
}

QStatusBar {
    background-color: #1e293b;
}
"""


def apply_theme(app):
    app.setStyleSheet(APP_STYLE)
