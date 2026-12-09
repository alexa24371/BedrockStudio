
import sys

from PySide6.QtWidgets import QApplication

from app.main_window import MainWindow

from ui.styles.theme import apply_theme

def create_application():

    app = QApplication(sys.argv)

    app.setApplicationName("Bedrock Studio")
    app.setOrganizationName("Bedrock Studio")

    app.setStyle("Fusion")
    apply_theme(app)

    window = MainWindow()
    window.show()

    return app, window
