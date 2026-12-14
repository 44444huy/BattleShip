STYLE = """
QWidget { background: #f2f7fb; color: #173149; font-size: 14px; }
QWidget#masthead, QWidget#masthead QLabel { background: #102c46; color: #fff; }
QLabel#brand { font-size: 25px; font-weight: 800; }
QLabel#network { color: #b8edf1; font-weight: 600; }
QLabel[role='title'] { font-size: 25px; font-weight: 750; }
QLabel[role='heading'] { font-size: 16px; font-weight: 700; }
QLabel[role='boardHeading'] { background: #deedf4; border-radius: 5px; padding: 4px 9px; font-size: 15px; font-weight: 700; }
QLabel[role='muted'] { color: #425d73; }
QLabel#notice { background: #dfedf2; color: #163f50; padding: 10px 16px; }
QLabel#notice[error='true'] { background: #ffe7e3; color: #852b20; }
QLabel#clock { background: #173e5c; color: white; padding: 6px 12px; border-radius: 6px; font-size: 20px; font-weight: 700; }
QLabel#queueTimer { background: #deedf4; color: #123954; padding: 6px 10px; border-radius: 6px; font-weight: 700; }
QFrame#invitationCard { background: #f2f7fb; border: 2px solid #c3d8e5; border-radius: 8px; }
QFrame#invitationCard[incoming='true'] { background: #e5f4f0; border-color: #398375; }
QFrame#invitationCard QLabel { background: transparent; }
QWidget#loginCard { background: white; border: 1px solid #c3d8e5; border-radius: 10px; }
QWidget#loginCard QLabel { background: transparent; }
QLineEdit, QComboBox, QSpinBox, QListWidget, QTableWidget { background: white; border: 1px solid #9db7c8; border-radius: 5px; padding: 5px; }
QLineEdit:focus, QSpinBox:focus, QComboBox:focus { border-color: #00777e; }
QHeaderView::section { background: #e3edf3; border: 0; padding: 6px; font-weight: 600; }
QTableWidget, QListWidget { selection-background-color: #146476; selection-color: white; }
QPushButton { background: white; border: 1px solid #8eaabc; border-radius: 6px; padding: 7px 12px; }
QPushButton[primary='true'] { background: #006876; color: white; border-color: #006876; font-weight: 700; }
QPushButton:hover { border-color: #004e64; background: #e1f4f7; color: #173149; }
QPushButton:focus, QToolButton:focus { border: 2px solid #00566e; }
QPushButton:disabled { background: #edf2f6; border-color: #cddbe3; color: #596874; }
QPushButton#fleetShip { background: #fff; border-color: #b5cbd8; padding: 4px 5px; text-align: left; }
QPushButton#fleetShip[placed='true'] { background: #e8f5ee; border-color: #92b8a4; }
QPushButton#fleetShip:hover { background: #edf6fa; border-color: #4b8099; }
QPushButton#fleetShip:checked { background: #dbeefb; border: 2px solid #28668b; padding: 3px 4px; font-weight: 700; }
QPushButton#fleetShip:focus { border-color: #043f69; }
QToolButton#boardCell { background: #e1f2f9; color: #174761; border: 1px solid #a9ccdc; border-radius: 3px; font-size: 17px; font-weight: 800; }
QToolButton#boardCell[mark='S'] { background: #d5f1ec; border-color: #76b5aa; color: #08746e; }
QToolButton#boardCell[mark='X'] { background: #ffe4d7; border-color: #dca893; color: #8a341e; }
QToolButton#boardCell[mark='O'] { background: #eff4f6; color: #3a657d; }
QToolButton#boardCell[mark='sunk'] { background: #9b3a31; border-color: #7c2d25; color: white; }
QToolButton#boardCell[hasHull='true'] { background: #e1f2f9; border-color: #a9ccdc; }
QToolButton#boardCell:enabled:hover { background: #abe4e7; color: #123747; border-color: #16838b; }
QToolButton#boardCell:focus { border: 2px solid #00566e; }
QTabWidget::pane { border: 1px solid #b8cfde; }
QTabBar::tab { background: #e3edf3; border: 1px solid #c3d8e5; padding: 7px 13px; }
QTabBar::tab:selected { background: #fff; font-weight: 700; }
"""
