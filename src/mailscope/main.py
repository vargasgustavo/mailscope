"""MailScope entry point."""

from __future__ import annotations

import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtGui import QFont, QGuiApplication
    from PySide6.QtWidgets import QApplication

    from mailscope import __version__
    from mailscope.application.services import Library, app_data_dir
    from mailscope.infrastructure.logging_setup import setup_logging

    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    QCoreApplication.setOrganizationName("MailScope")
    QCoreApplication.setApplicationName("MailScope")
    QCoreApplication.setApplicationVersion(__version__)
    app = QApplication(argv)
    app.setFont(QFont("Segoe UI", 10))
    setup_logging(app_data_dir() / "logs")

    from mailscope.presentation.dialogs.dialogs import settings
    from mailscope.presentation.windows.main_window import MainWindow

    persistent = settings().value("privacy/persistent_index", True, type=bool) and "--temp" not in argv
    lib = Library(temporary=not persistent)
    win = MainWindow(lib)
    win.show()
    files = [Path(a) for a in argv[1:] if not a.startswith("--")]
    if files:
        win.open_paths(files)
    code = app.exec()
    lib.close()
    return code


if __name__ == "__main__":
    raise SystemExit(main())
