"""Design tokens and Fluent / Modern Outlook Qt Style Sheets (light & dark)."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QGuiApplication, QPalette


@dataclass(frozen=True)
class Tokens:
    bg: str
    surface: str
    sidebar: str
    rail: str
    header_bg: str
    header_text: str
    header_input: str
    border: str
    divider: str
    text: str
    text2: str
    primary: str
    primary_hover: str
    primary_soft: str
    hover: str
    success: str
    error: str
    warning: str
    warning_bg: str
    selection_text: str
    is_dark: bool


LIGHT = Tokens(
    bg="#F5F7FA",
    surface="#FFFFFF",
    sidebar="#F0F2F5",
    rail="#E9EDF2",
    header_bg="#0F6CBD",
    header_text="#FFFFFF",
    header_input="#FFFFFF",
    border="#DDE1E7",
    divider="#E8ECF1",
    text="#20242B",
    text2="#626A76",
    primary="#0F6CBD",
    primary_hover="#115EA3",
    primary_soft="#EBF3FC",
    hover="#E6EBF1",
    success="#15803D",
    error="#B91C1C",
    warning="#B45309",
    warning_bg="#FEF8EC",
    selection_text="#FFFFFF",
    is_dark=False,
)

DARK = Tokens(
    bg="#14161A",
    surface="#1D2025",
    sidebar="#191B20",
    rail="#131519",
    header_bg="#182230",
    header_text="#E8EBF0",
    header_input="#252A33",
    border="#30343B",
    divider="#272B32",
    text="#E8EBF0",
    text2="#A1A8B3",
    primary="#60A5FA",
    primary_hover="#3B82F6",
    primary_soft="#1E2D42",
    hover="#252A33",
    success="#4ADE80",
    error="#F87171",
    warning="#FBBF24",
    warning_bg="#2B2416",
    selection_text="#0B1220",
    is_dark=True,
)


def resolve(mode: str) -> Tokens:
    if mode == "dark":
        return DARK
    if mode == "light":
        return LIGHT
    hints = QGuiApplication.styleHints()
    return DARK if hints.colorScheme() == Qt.ColorScheme.Dark else LIGHT


def stylesheet(t: Tokens, font_pt: int = 10, density: str = "normal") -> str:
    pad = {"compact": 3, "normal": 5, "comfortable": 8}.get(density, 5)
    search_fg = t.text if not t.is_dark else t.header_text
    return f"""
* {{ font-family: "Segoe UI", sans-serif; font-size: {font_pt}pt; }}
QMainWindow, QDialog, QWidget#central {{ background: {t.bg}; color: {t.text}; }}
QWidget {{ color: {t.text}; }}

/* ---- Menu Bar (subtle, integrated) ---- */
QMenuBar {{ background: {t.header_bg}; color: {t.header_text}; border: none; padding: 1px 6px; font-size: {max(8, font_pt - 1)}pt; }}
QMenuBar::item {{ background: transparent; color: {t.header_text}; padding: 3px 8px; border-radius: 4px; }}
QMenuBar::item:selected {{ background: rgba(255, 255, 255, 0.16); }}

/* ---- Outlook Top App Header ---- */
QFrame#appHeader {{ background: {t.header_bg}; border: none; }}
QLabel#brandTitle {{ color: {t.header_text}; font-size: {font_pt + 2}pt; font-weight: 600; padding-left: 2px; }}
QFrame#searchBox {{ background: {t.header_input}; border: 1px solid transparent; border-radius: 6px; }}
QFrame#searchBox:focus-within {{ border: 1px solid {t.primary}; }}
QLineEdit#globalSearch {{ background: transparent; color: {search_fg}; border: none; padding: 5px 6px; }}
QLineEdit#globalSearch[error="true"] {{ color: {t.error}; }}
QToolButton#headerBtn {{ background: transparent; color: {t.header_text}; border: none; border-radius: 5px; padding: 5px 8px; }}
QToolButton#headerBtn:hover {{ background: rgba(255, 255, 255, 0.16); }}
QToolButton#headerBtn:checked {{ background: rgba(255, 255, 255, 0.24); }}
QToolButton#searchFilterBtn {{ background: transparent; color: {t.text2}; border: none; border-radius: 4px; padding: 3px 8px; }}
QToolButton#searchFilterBtn:hover {{ background: {t.hover}; color: {t.text}; }}

/* ---- Outlook Command Ribbon ---- */
QFrame#commandBar {{ background: {t.surface}; border-bottom: 1px solid {t.border}; }}
QToolButton#ribbonPrimary {{ background: {t.primary}; color: {t.selection_text}; border: none; border-radius: 5px;
    padding: 5px 12px; font-weight: 600; }}
QToolButton#ribbonPrimary:hover {{ background: {t.primary_hover}; }}
QToolButton#ribbonBtn {{ background: transparent; color: {t.text}; border: 1px solid transparent; border-radius: 5px;
    padding: 5px 9px; }}
QToolButton#ribbonBtn:hover {{ background: {t.hover}; }}
QToolButton#ribbonBtn:pressed, QToolButton#ribbonBtn:checked {{ background: {t.primary_soft}; color: {t.primary}; }}
QFrame#ribbonSep {{ background: {t.border}; max-width: 1px; min-width: 1px; margin: 4px 4px; }}

/* ---- Outlook Left Navigation Rail ---- */
QFrame#navRail {{ background: {t.rail}; border-right: 1px solid {t.border}; }}
QToolButton#railBtn {{ background: transparent; border: none; border-left: 3px solid transparent; border-radius: 0px;
    padding: 10px 0px; }}
QToolButton#railBtn:hover {{ background: {t.hover}; }}
QToolButton#railBtn:checked {{ background: {t.primary_soft}; border-left: 3px solid {t.primary}; }}

/* ---- Sidebar Folder Tree ---- */
QTreeView#sidebar {{ background: {t.sidebar}; border: none; padding: 6px 4px; outline: 0; }}
QTreeView#sidebar::branch {{ background: transparent; border: none; }}
QTreeView#sidebar::item {{ padding: {pad}px 8px; border-radius: 5px; margin: 1px 2px; border: none; }}
QTreeView#sidebar::item:hover:!selected {{ background: {t.hover}; }}
QTreeView#sidebar::item:selected {{ background: {t.primary_soft}; color: {t.primary}; font-weight: 600; }}
QTreeView#sidebar::item:focus {{ border: none; outline: none; }}

/* ---- Middle Message List Pane ---- */
QFrame#listHeader {{ background: {t.surface}; border-bottom: 1px solid {t.border}; }}
QLabel#listTitle {{ font-size: {font_pt + 1}pt; font-weight: 600; color: {t.text}; }}
QToolButton#filterPill {{ background: transparent; color: {t.text2}; border: none; border-bottom: 2px solid transparent;
    padding: 5px 10px; font-weight: 500; }}
QToolButton#filterPill:hover {{ color: {t.text}; background: {t.bg}; }}
QToolButton#filterPill:checked {{ color: {t.primary}; border-bottom: 2px solid {t.primary}; font-weight: 600; }}
QTableView#messageList {{ background: {t.surface}; border: none; outline: 0; }}
QTableView#messageList::item {{ border: none; padding: 0px; }}
QTableView#messageList::item:selected {{ border: none; background: transparent; }}
QTableView#messageList::item:focus {{ border: none; outline: none; }}

/* ---- Reading Pane (Outlook Card Style) ---- */
QWidget#readingOuter {{ background: {t.bg}; }}
QFrame#readingCard {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 8px; }}
QFrame#messageHeader {{ background: {t.surface}; border-bottom: 1px solid {t.divider}; border-top-left-radius: 8px; border-top-right-radius: 8px; }}
QLabel#subject {{ font-size: {font_pt + 5}pt; font-weight: 600; color: {t.text}; }}
QLabel#senderName {{ font-size: {font_pt}pt; font-weight: 600; color: {t.text}; }}
QLabel#muted {{ color: {t.text2}; }}
QLabel#dateBadge {{ color: {t.text2}; font-size: {max(8, font_pt - 1)}pt; }}
QLabel#originPill {{ background: {t.sidebar}; color: {t.text2}; border: 1px solid {t.border}; border-radius: 4px;
    padding: 1px 6px; font-size: {max(8, font_pt - 2)}pt; font-weight: 600; }}
QLabel#banner {{ background: {t.warning_bg}; color: {t.text}; border: 1px solid {t.border};
    border-left: 3px solid {t.warning}; border-radius: 4px; padding: 6px 10px; font-size: {max(8, font_pt - 1)}pt; }}

/* ---- Attachment Chips ---- */
QListWidget#attChips {{ background: transparent; border: none; outline: 0; }}
QListWidget#attChips::item {{ background: {t.bg}; border: 1px solid {t.border}; border-radius: 6px;
    padding: 4px 10px; margin: 2px 6px 2px 0px; }}
QListWidget#attChips::item:hover {{ border-color: {t.primary}; background: {t.primary_soft}; }}
QListWidget#attChips::item:selected {{ border-color: {t.primary}; background: {t.primary_soft}; color: {t.primary}; }}

/* ---- Tabs & Inputs ---- */
QTabWidget::pane {{ border: none; border-top: 1px solid {t.divider}; background: {t.surface}; }}
QTabBar::tab {{ background: transparent; color: {t.text2}; padding: 7px 10px; border: none;
    border-bottom: 2px solid transparent; font-size: {max(8, font_pt - 1)}pt; }}
QTabBar::tab:hover {{ color: {t.text}; }}
QTabBar::tab:selected {{ color: {t.primary}; border-bottom: 2px solid {t.primary}; font-weight: 600; }}
QTextBrowser, QPlainTextEdit {{ background: {t.surface}; border: none; color: {t.text}; }}

QLineEdit, QComboBox, QSpinBox, QDateEdit, QTextEdit {{ background: {t.surface}; border: 1px solid {t.border};
    border-radius: 5px; padding: 4px 8px; selection-background-color: {t.primary}; selection-color: {t.selection_text}; }}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {{ border: 1px solid {t.primary}; }}
QComboBox#sortCombo {{ border: 1px solid transparent; background: transparent; color: {t.text2}; padding: 2px 6px; }}
QComboBox#sortCombo:hover {{ background: {t.hover}; color: {t.text}; border-radius: 4px; }}

QPushButton {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 5px; padding: 5px 14px; }}
QPushButton:hover {{ border-color: {t.primary}; background: {t.primary_soft}; }}
QPushButton:default, QPushButton[primary="true"] {{ background: {t.primary}; color: {t.selection_text};
    border-color: {t.primary}; font-weight: 600; }}
QPushButton:default:hover, QPushButton[primary="true"]:hover {{ background: {t.primary_hover}; }}
QPushButton:disabled {{ color: {t.text2}; }}

QToolButton#actionPill {{ background: transparent; color: {t.text}; border: 1px solid {t.border}; border-radius: 5px;
    padding: 4px 9px; font-size: {max(8, font_pt - 1)}pt; }}
QToolButton#actionPill:hover {{ background: {t.hover}; border-color: {t.primary}; }}
QToolButton#actionPill:checked {{ background: {t.primary_soft}; color: {t.primary}; border-color: {t.primary}; }}

/* ---- Tables, Splitters, Menus & Status ---- */
QTableView, QTreeWidget, QListWidget {{ background: {t.surface}; border: none; outline: 0; }}
QHeaderView::section {{ background: {t.surface}; color: {t.text2}; border: none; border-bottom: 1px solid {t.border};
    border-right: 1px solid {t.divider}; padding: 5px 8px; font-weight: 600; }}
QSplitter::handle {{ background: {t.border}; }}
QSplitter::handle:horizontal {{ width: 1px; }}
QSplitter::handle:vertical {{ height: 1px; }}

QStatusBar {{ background: {t.surface}; border-top: 1px solid {t.border}; color: {t.text2}; font-size: {max(8, font_pt - 1)}pt; }}
QStatusBar QLabel {{ color: {t.text2}; padding: 0 8px; }}
QProgressBar {{ border: 1px solid {t.border}; border-radius: 3px; background: {t.bg}; height: 8px; }}
QProgressBar::chunk {{ background: {t.primary}; border-radius: 2px; }}

QLabel#welcomeTitle {{ font-size: {font_pt + 14}pt; font-weight: 600; color: {t.text}; }}
QFrame#dropZone {{ border: 2px dashed {t.border}; border-radius: 12px; background: {t.surface}; }}
QFrame#dropZone[active="true"] {{ border-color: {t.primary}; background: {t.primary_soft}; }}
QLabel#formatChip {{ background: {t.sidebar}; color: {t.text2}; border: 1px solid {t.border}; border-radius: 10px;
    padding: 2px 10px; font-size: {max(8, font_pt - 1)}pt; font-weight: 600; }}

QMenu {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 6px; padding: 4px; }}
QMenu::item {{ padding: 6px 24px 6px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {t.primary_soft}; color: {t.primary}; }}
QListWidget#settingsNav {{ background: {t.sidebar}; padding: 6px; }}
QListWidget#settingsNav::item {{ padding: 7px 10px; border-radius: 5px; margin: 1px 0px; }}
QListWidget#settingsNav::item:selected {{ background: {t.primary_soft}; color: {t.primary}; font-weight: 600; }}
QDockWidget::title {{ background: {t.surface}; padding: 6px 10px; border-bottom: 1px solid {t.border}; font-weight: 600; }}

/* ---- Scrollbars (slim Fluent style) ---- */
QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.border}; border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: {t.text2}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
QScrollBar:horizontal {{ background: transparent; height: 9px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t.border}; border-radius: 4px; min-width: 28px; }}
QScrollBar::handle:horizontal:hover {{ background: {t.text2}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0px; }}
"""


def palette(t: Tokens) -> QPalette:
    p = QPalette()
    p.setColor(QPalette.Window, QColor(t.bg))
    p.setColor(QPalette.Base, QColor(t.surface))
    p.setColor(QPalette.AlternateBase, QColor(t.bg))
    p.setColor(QPalette.Text, QColor(t.text))
    p.setColor(QPalette.WindowText, QColor(t.text))
    p.setColor(QPalette.Button, QColor(t.surface))
    p.setColor(QPalette.ButtonText, QColor(t.text))
    p.setColor(QPalette.Highlight, QColor(t.primary))
    p.setColor(QPalette.HighlightedText, QColor(t.selection_text))
    p.setColor(QPalette.Link, QColor(t.primary))
    p.setColor(QPalette.PlaceholderText, QColor(t.text2))
    p.setColor(QPalette.ToolTipBase, QColor(t.surface))
    p.setColor(QPalette.ToolTipText, QColor(t.text))
    return p
