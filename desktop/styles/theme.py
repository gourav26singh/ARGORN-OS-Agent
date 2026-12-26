"""
AURIC Desktop Theme
Dark navy/futuristic color scheme with cyan and electric-blue highlights.
"""

# ── Color palette ─────────────────────────────────────────────────────────────
BACKGROUND   = '#0a0e1a'
SURFACE      = '#0d1117'
CARD         = '#1a1f2e'
ACCENT_CYAN  = '#00d4ff'
ACCENT_BLUE  = '#0066ff'
ACCENT_GREEN = '#00ff88'
TEXT_PRIMARY   = '#e8f4fd'
TEXT_SECONDARY = '#7a9bb5'
BORDER       = '#1e3a5f'
WARNING      = '#ff9500'
ERROR        = '#ff4757'

# ── Complete QSS Stylesheet ───────────────────────────────────────────────────
DARK_THEME = f"""
/* ── Global ──────────────────────────────────────────────────────── */
* {{
    font-family: "Segoe UI", "Arial", sans-serif;
    font-size: 13px;
    color: {TEXT_PRIMARY};
    outline: none;
}}

QMainWindow {{
    background-color: {BACKGROUND};
}}

QWidget {{
    background-color: {BACKGROUND};
    color: {TEXT_PRIMARY};
}}

QWidget#sidebar {{
    background-color: {SURFACE};
    border-right: 1px solid {BORDER};
}}

QWidget#topbar {{
    background-color: {SURFACE};
    border-bottom: 1px solid {BORDER};
}}

QWidget#card {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}

QWidget#card:hover {{
    border: 1px solid {ACCENT_CYAN};
    box-shadow: 0 0 8px {ACCENT_CYAN};
}}

/* ── Frames ──────────────────────────────────────────────────────── */
QFrame {{
    background-color: transparent;
    color: {TEXT_PRIMARY};
}}

QFrame#glowCard {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}

QFrame#separator {{
    background-color: {BORDER};
    max-height: 1px;
    min-height: 1px;
}}

/* ── Labels ──────────────────────────────────────────────────────── */
QLabel {{
    background-color: transparent;
    color: {TEXT_PRIMARY};
}}

QLabel#title {{
    font-size: 22px;
    font-weight: bold;
    color: {ACCENT_CYAN};
    letter-spacing: 3px;
}}

QLabel#subtitle {{
    font-size: 11px;
    color: {TEXT_SECONDARY};
    letter-spacing: 1px;
}}

QLabel#sectionHeader {{
    font-size: 11px;
    font-weight: bold;
    color: {TEXT_SECONDARY};
    letter-spacing: 2px;
    text-transform: uppercase;
}}

QLabel#statusPill {{
    background-color: {ACCENT_GREEN};
    color: #000000;
    border-radius: 8px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: bold;
}}

QLabel#statusPillOffline {{
    background-color: {ERROR};
    color: #ffffff;
    border-radius: 8px;
    padding: 2px 10px;
    font-size: 11px;
    font-weight: bold;
}}

/* ── Buttons ─────────────────────────────────────────────────────── */
QPushButton {{
    background-color: {CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 7px 16px;
    font-size: 13px;
    font-weight: 500;
}}

QPushButton:hover {{
    background-color: #1e2a3f;
    border: 1px solid {ACCENT_CYAN};
    color: {ACCENT_CYAN};
}}

QPushButton:pressed {{
    background-color: #0d1a2e;
    border: 1px solid {ACCENT_BLUE};
}}

QPushButton:disabled {{
    background-color: {SURFACE};
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER};
}}

QPushButton#primary {{
    background-color: {ACCENT_BLUE};
    color: #ffffff;
    border: none;
    font-weight: bold;
}}

QPushButton#primary:hover {{
    background-color: #0077ff;
    border: 1px solid {ACCENT_CYAN};
}}

QPushButton#danger {{
    background-color: {ERROR};
    color: #ffffff;
    border: none;
    font-weight: bold;
}}

QPushButton#danger:hover {{
    background-color: #ff6070;
}}

QPushButton#navBtn {{
    background-color: transparent;
    border: none;
    border-radius: 8px;
    padding: 10px 8px;
    text-align: left;
    color: {TEXT_SECONDARY};
    font-size: 13px;
}}

QPushButton#navBtn:hover {{
    background-color: {CARD};
    color: {ACCENT_CYAN};
}}

QPushButton#navBtn[active="true"] {{
    background-color: {CARD};
    color: {ACCENT_CYAN};
    border-left: 3px solid {ACCENT_CYAN};
}}

QPushButton#quickCmd {{
    background-color: {SURFACE};
    color: {ACCENT_CYAN};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 12px;
    text-align: left;
}}

QPushButton#quickCmd:hover {{
    background-color: {CARD};
    border: 1px solid {ACCENT_CYAN};
}}

QPushButton#sendBtn {{
    background-color: {ACCENT_BLUE};
    color: #ffffff;
    border: none;
    border-radius: 20px;
    padding: 8px 20px;
    font-weight: bold;
    min-width: 70px;
}}

QPushButton#sendBtn:hover {{
    background-color: #0077ff;
}}

QPushButton#voiceBtn {{
    background-color: {CARD};
    color: {ACCENT_CYAN};
    border: 1px solid {ACCENT_CYAN};
    border-radius: 20px;
    padding: 8px 14px;
    font-size: 14px;
}}

QPushButton#voiceBtn:hover {{
    background-color: {ACCENT_CYAN};
    color: #000000;
}}

/* ── Text Inputs ─────────────────────────────────────────────────── */
QLineEdit {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 8px 12px;
    selection-background-color: {ACCENT_BLUE};
}}

QLineEdit:focus {{
    border: 1px solid {ACCENT_CYAN};
    background-color: #0f1520;
}}

QLineEdit:disabled {{
    color: {TEXT_SECONDARY};
    background-color: {BACKGROUND};
}}

QTextEdit {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 8px;
    selection-background-color: {ACCENT_BLUE};
}}

QTextEdit:focus {{
    border: 1px solid {ACCENT_CYAN};
}}

/* ── Scroll areas ────────────────────────────────────────────────── */
QScrollArea {{
    background-color: transparent;
    border: none;
}}

QScrollBar:vertical {{
    background: {SURFACE};
    width: 8px;
    margin: 0px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background: {BORDER};
    border-radius: 4px;
    min-height: 20px;
}}

QScrollBar::handle:vertical:hover {{
    background: {ACCENT_BLUE};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0px;
}}

QScrollBar:horizontal {{
    background: {SURFACE};
    height: 8px;
    border-radius: 4px;
}}

QScrollBar::handle:horizontal {{
    background: {BORDER};
    border-radius: 4px;
    min-width: 20px;
}}

QScrollBar::handle:horizontal:hover {{
    background: {ACCENT_BLUE};
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0px;
}}

/* ── List Widget ─────────────────────────────────────────────────── */
QListWidget {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    color: {TEXT_PRIMARY};
    outline: none;
}}

QListWidget::item {{
    padding: 6px 10px;
    border-bottom: 1px solid {BACKGROUND};
}}

QListWidget::item:selected {{
    background-color: {CARD};
    color: {ACCENT_CYAN};
}}

QListWidget::item:hover {{
    background-color: {CARD};
}}

/* ── ComboBox ────────────────────────────────────────────────────── */
QComboBox {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 7px 12px;
    min-width: 120px;
}}

QComboBox:hover {{
    border: 1px solid {ACCENT_CYAN};
}}

QComboBox::drop-down {{
    subcontrol-origin: padding;
    subcontrol-position: top right;
    width: 24px;
    border-left: 1px solid {BORDER};
    border-radius: 0 6px 6px 0;
}}

QComboBox QAbstractItemView {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    color: {TEXT_PRIMARY};
    selection-background-color: {ACCENT_BLUE};
}}

/* ── Progress Bars ───────────────────────────────────────────────── */
QProgressBar {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 4px;
    text-align: center;
    color: {TEXT_PRIMARY};
    font-size: 11px;
    min-height: 14px;
    max-height: 14px;
}}

QProgressBar::chunk {{
    background-color: {ACCENT_CYAN};
    border-radius: 4px;
}}

QProgressBar#cpuBar::chunk {{
    background-color: {ACCENT_BLUE};
}}

QProgressBar#ramBar::chunk {{
    background-color: {ACCENT_CYAN};
}}

QProgressBar#diskBar::chunk {{
    background-color: {ACCENT_GREEN};
}}

/* ── Sliders ─────────────────────────────────────────────────────── */
QSlider::groove:horizontal {{
    background: {BORDER};
    height: 4px;
    border-radius: 2px;
}}

QSlider::handle:horizontal {{
    background: {ACCENT_CYAN};
    width: 14px;
    height: 14px;
    border-radius: 7px;
    margin: -5px 0;
}}

QSlider::sub-page:horizontal {{
    background: {ACCENT_BLUE};
    border-radius: 2px;
}}

/* ── Tab Widget ──────────────────────────────────────────────────── */
QTabWidget::pane {{
    border: 1px solid {BORDER};
    background-color: {SURFACE};
    border-radius: 6px;
}}

QTabBar::tab {{
    background-color: {BACKGROUND};
    color: {TEXT_SECONDARY};
    padding: 8px 20px;
    border: 1px solid {BORDER};
    border-bottom: none;
    border-radius: 4px 4px 0 0;
    margin-right: 2px;
}}

QTabBar::tab:selected {{
    background-color: {SURFACE};
    color: {ACCENT_CYAN};
    border-bottom: 2px solid {ACCENT_CYAN};
}}

QTabBar::tab:hover {{
    color: {ACCENT_CYAN};
}}

/* ── Splitter ────────────────────────────────────────────────────── */
QSplitter::handle {{
    background: {BORDER};
}}

QSplitter::handle:horizontal {{
    width: 2px;
}}

QSplitter::handle:vertical {{
    height: 2px;
}}

/* ── Menu ────────────────────────────────────────────────────────── */
QMenuBar {{
    background-color: {SURFACE};
    color: {TEXT_PRIMARY};
    border-bottom: 1px solid {BORDER};
    padding: 2px 0px;
}}

QMenuBar::item {{
    padding: 4px 12px;
    background: transparent;
}}

QMenuBar::item:selected {{
    background-color: {CARD};
    color: {ACCENT_CYAN};
}}

QMenu {{
    background-color: {CARD};
    border: 1px solid {BORDER};
    color: {TEXT_PRIMARY};
    border-radius: 6px;
    padding: 4px 0;
}}

QMenu::item {{
    padding: 6px 24px 6px 16px;
}}

QMenu::item:selected {{
    background-color: {ACCENT_BLUE};
    color: #ffffff;
}}

QMenu::separator {{
    height: 1px;
    background: {BORDER};
    margin: 4px 8px;
}}

/* ── Status bar ──────────────────────────────────────────────────── */
QStatusBar {{
    background-color: {SURFACE};
    color: {TEXT_SECONDARY};
    border-top: 1px solid {BORDER};
    font-size: 11px;
    padding: 2px 8px;
}}

QStatusBar::item {{
    border: none;
}}

/* ── Tool bar ────────────────────────────────────────────────────── */
QToolBar {{
    background-color: {SURFACE};
    border: none;
    border-bottom: 1px solid {BORDER};
    spacing: 4px;
    padding: 4px;
}}

QToolBar::separator {{
    background: {BORDER};
    width: 1px;
    margin: 4px 2px;
}}

/* ── Table Widget ────────────────────────────────────────────────── */
QTableWidget {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 6px;
    gridline-color: {BORDER};
    color: {TEXT_PRIMARY};
    outline: none;
}}

QTableWidget::item {{
    padding: 6px 10px;
}}

QTableWidget::item:selected {{
    background-color: {CARD};
    color: {ACCENT_CYAN};
}}

QHeaderView::section {{
    background-color: {CARD};
    color: {TEXT_SECONDARY};
    border: none;
    border-right: 1px solid {BORDER};
    border-bottom: 1px solid {BORDER};
    padding: 6px 10px;
    font-weight: bold;
    font-size: 11px;
}}

/* ── CheckBox ────────────────────────────────────────────────────── */
QCheckBox {{
    color: {TEXT_PRIMARY};
    spacing: 8px;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {BORDER};
    border-radius: 3px;
    background: {SURFACE};
}}

QCheckBox::indicator:checked {{
    background: {ACCENT_CYAN};
    border: 1px solid {ACCENT_CYAN};
}}

QCheckBox::indicator:hover {{
    border: 1px solid {ACCENT_CYAN};
}}

/* ── Tooltip ─────────────────────────────────────────────────────── */
QToolTip {{
    background-color: {CARD};
    color: {TEXT_PRIMARY};
    border: 1px solid {ACCENT_CYAN};
    border-radius: 4px;
    padding: 4px 8px;
    font-size: 12px;
}}

/* ── GroupBox ────────────────────────────────────────────────────── */
QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 8px;
    margin-top: 14px;
    padding: 8px;
    color: {TEXT_SECONDARY};
    font-size: 11px;
    font-weight: bold;
}}

QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 6px;
    color: {ACCENT_CYAN};
}}

/* ── Dialog ──────────────────────────────────────────────────────── */
QDialog {{
    background-color: {SURFACE};
    border: 1px solid {BORDER};
}}

QDialogButtonBox QPushButton {{
    min-width: 80px;
}}
"""
