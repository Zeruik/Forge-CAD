"""Light and dark studio palettes, with a constant charcoal command bar."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette


def prepare_fonts(app):
    # Qt's headless Windows plugin does not enumerate the system font directory.
    if os.name == "nt" and not QFontDatabase.families():
        directory = Path(os.environ["WINDIR"]) / "Fonts"
        for filename in ("segoeui.ttf", "seguisb.ttf", "segoeuib.ttf", "msyh.ttc",
                         "msyhbd.ttc", "consola.ttf"):
            QFontDatabase.addApplicationFont(str(directory / filename))
    font = QFont()
    font.setFamilies(["Segoe UI", "Microsoft YaHei UI", "Noto Sans CJK SC", "DejaVu Sans"])
    font.setPixelSize(13)
    app.setFont(font)


def colors(dark):
    if dark:
        return dict(bg="#22282B", paper="#1C2124", ink="#F4F5F2", mid="#B2BDC0", faint="#92A1A5",
                    line="#373E42", wash="#293034", field="#262D30", hot="#F09961", hotbg="#412D22",
                    good="#6CCDAD", goodbg="#193E35", bad="#FF9A84", badbg="#492C28", head="#15191C")
    return dict(bg="#F3F3EF", paper="#FDFDFC", ink="#1C262B", mid="#566268", faint="#6D797E",
                line="#DEE2DF", wash="#F1F3F1", field="#F7F8F6", hot="#AC4A1D", hotbg="#FCEADF",
                good="#19725B", goodbg="#E2F4EB", bad="#AF3521", badbg="#FEEAE4", head="#15191C")


def style(window, dark):
    p = colors(dark)
    palette = QPalette()
    for role, key in ((QPalette.Window, "paper"), (QPalette.Base, "field"),
                      (QPalette.Text, "ink"), (QPalette.WindowText, "ink"),
                      (QPalette.Button, "paper"), (QPalette.ButtonText, "ink"),
                      (QPalette.Highlight, "hot"), (QPalette.HighlightedText, "paper"),
                      (QPalette.PlaceholderText, "faint")):
        palette.setColor(role, QColor(p[key]))
    window.setPalette(palette)
    qss = """
    QMainWindow, QDialog, QFrame#shell, QFrame#panel, QFrame#fields, QFrame#paper, QScrollArea,
    QScrollArea > QWidget > QWidget {background:@paper; color:@ink;}
    QLabel {color:@ink; background:transparent;}
    QLabel[role="label"] {color:@mid; font-size:13px;}
    QLabel[role="small"] {color:@faint; font-size:12px;}
    QLabel[role="tiny"] {color:@mid; font-size:11px;}
    QLabel[role="title"] {font-size:17px; font-weight:650;}
    QLabel[role="section"] {font-size:13px; font-weight:650;}
    QLabel[role="metric"] {font-size:19px; font-weight:600;}
    QLabel[role="hint"] {color:@hot; font-size:12px; font-weight:600;}
    QLabel[role="mono"] {font-family:'Consolas','DejaVu Sans Mono'; font-size:12px; color:@mid;}
    QLabel[role="badge"] {font-size:11px; font-weight:600; color:@mid; background:@wash;
                         padding:2px 6px; border-radius:4px;}
    QLabel[role="pass"] {color:@good; background:@goodbg; border-radius:5px; padding:5px 8px; font-weight:600;}
    QLabel[role="ok"] {color:@good; font-size:12px; font-weight:600;}
    QLabel[role="error"] {color:@bad; font-size:12px; background:@badbg; padding:6px; border-radius:5px;}
    QFrame#bar {background:@head;}
    QFrame#bar QLabel {color:#EBEDEB;}
    QLabel#brand {font-size:23px; font-weight:700; letter-spacing:-0.6px;}
    QLabel#filename {font-weight:550; font-size:13px;}
    QLabel#rev {font-size:11px; color:#AAB4B8; border:1px solid #424A4F; border-radius:4px; padding:2px 6px;}
    QFrame#rule {background:@line;}
    QFrame#barRule {background:#3D4447;}
    QFrame#stage {background:@bg;}
    QFrame#console {background:@paper; border:1px solid @line; border-radius:12px;}
    QFrame#surface {background:@wash; border-radius:8px;}
    QFrame#float {background:@paper; border:1px solid @line; border-radius:7px;}
    QFrame#footer {background:@paper; border-top:1px solid @line;}
    QFrame#notice {background:@paper; border:1px solid @line; border-radius:8px;}
    QPushButton {border:1px solid transparent; padding:4px 8px; border-radius:6px;
                 color:@ink; background:transparent; font-weight:500;}
    QPushButton:hover {background:@wash;}
    QPushButton:focus {border:1px solid #D9743C;}
    QPushButton:disabled {color:@faint;}
    QPushButton[role="bar"] {color:#ECF0EF; padding:0 5px;}
    QPushButton[role="bar"]:hover {background:#333C40;}
    QPushButton[role="bar"]:disabled {color:#738084;}
    QPushButton[role="primary"] {background:#D9743C; color:#20170F; padding:4px 14px; font-weight:650;}
    QPushButton[role="primary"]:hover {background:#F39560;}
    QPushButton[role="primary"]:pressed {background:#BE5928;}
    QPushButton[role="primary"]:disabled {background:#805941; color:#CCB5A8;}
    QPushButton[role="action"] {background:@ink; color:@paper; font-weight:600;}
    QPushButton[role="action"]:hover {background:#D9743C; color:#13181B;}
    QPushButton[role="action"]:disabled {background:@wash; color:@faint;}
    QPushButton[role="line"] {border:1px solid @line; background:@paper; color:@mid;}
    QPushButton[role="line"]:hover {border-color:@faint; color:@ink;}
    QPushButton[role="danger"] {color:@bad; background:@badbg;}
    QPushButton[role="quiet"] {font-size:12px; color:@mid; padding:1px 5px;}
    QPushButton[role="part"] {text-align:left; padding-left:11px; color:@mid; font-size:13px;}
    QPushButton[role="part"]:checked {background:@hotbg; color:@hot; font-weight:650;}
    QPushButton[role="mode"] {padding:1px;}
    QPushButton[role="mode"]:checked {background:@hotbg; color:@hot;}
    QPushButton[role="tab"] {color:@mid; border-radius:0; border:none; border-bottom:2px solid @line;}
    QPushButton[role="tab"]:checked {color:@ink; font-weight:650; border-bottom-color:#D9743C;}
    QListWidget {background:transparent; color:@mid; border:0; outline:0; padding:0; font-size:13px;}
    QListWidget::item {padding:4px 6px; border-radius:5px; margin:1px 0;}
    QListWidget::item:hover {background:@wash; color:@ink;}
    QListWidget::item:selected {background:@hotbg; color:@hot;}
    QListWidget#history {font-size:12px;}
    QLineEdit {color:@ink; background:@field; border:1px solid @line; border-radius:5px;
               selection-background-color:#BC5928; selection-color:white; padding:4px 8px;}
    QLineEdit[changed="true"] {background:@hotbg; border-color:#DB976E;}
    QLineEdit:focus {border-color:#D9743C; background:@paper;}
    QLineEdit[invalid="true"] {background:@badbg; border-color:@bad;}
    QLineEdit#prompt {border:none; border-radius:0; background:transparent; font-size:14px; padding:0;}
    QDialog#cableRoutes QGroupBox, QDialog#cableRoutes QCheckBox {color:@ink;}
    QDialog#cableRoutes QGroupBox:disabled, QDialog#cableRoutes QCheckBox:disabled,
    QDialog#cableRoutes QLineEdit:disabled {color:@faint;}
    QDialog#cableRoutes QTabBar::tab {color:@mid; background:@wash; padding:6px 9px;
                                     border-bottom:2px solid @line;}
    QDialog#cableRoutes QTabBar::tab:selected {color:@hot; background:@hotbg; border-color:@hot;}
    QDialog#cableRoutes QTabWidget::pane {border:1px solid @line;}
    QDialog#cableRoutes QComboBox {background:@field; color:@ink; padding:3px;}
    QDialog#cableRoutes QComboBox QAbstractItemView {background:@paper; color:@ink;
                                                     selection-background-color:@hotbg; selection-color:@hot;}
    QScrollArea {border:0;}
    QScrollBar:vertical {background:transparent; width:7px; margin:0;}
    QScrollBar::handle:vertical {background:@line; border-radius:3px; min-height:22px;}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {height:0;}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {background:none;}
    QMenu {background:@paper; color:@ink; border:1px solid @line; padding:5px;}
    QMenu::item {padding:8px 18px; border-radius:4px;}
    QMenu::item:selected {background:@wash;}
    QMenu::separator {height:1px; background:@line; margin:4px;}
    QToolTip {background:#22282B; color:white; border:1px solid #404A4F; padding:5px;}
    """
    for name, value in sorted(p.items(), key=lambda item: -len(item[0])):
        qss = qss.replace("@" + name, value)
    window.setStyleSheet(qss)
    return p
