import sys
from collections.abc import Callable
from dataclasses import replace
from functools import partial
from html import escape
from math import ceil
from pathlib import Path
from sqlite3 import Error as DatabaseError
from uuid import uuid4

from PySide6.QtCore import (
    QAbstractAnimation, QEasingCurve, QPoint, QPointF, QPropertyAnimation, QRect, QSequentialAnimationGroup, QSize,
    Qt, QTimer, QVariantAnimation, Signal,
)
from PySide6.QtGui import (
    QAction, QActionGroup, QCloseEvent, QFocusEvent, QFont, QFontDatabase, QFontMetrics, QIcon, QKeySequence, QPaintEvent,
    QPainter, QShortcut,
)
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFrame, QGraphicsOpacityEffect, QGridLayout, QGroupBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QMainWindow, QMenu,
    QProgressBar, QPushButton, QRadioButton, QSizePolicy, QStackedWidget, QStyle, QStyleOptionFrame,
    QStyleOptionButton, QStyleOptionToolButton, QStylePainter, QToolButton, QToolTip,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget, QWidgetAction,
)

from appearance import Appearance
from custom_settings import UserSettings
from game import DEFAULT_CUSTOM_RANGES, LIMITS, ROUND_DURATIONS, Difficulty, GameRound, IntRange, Operation, ProblemRanges
from leaderboard import Leaderboard, ScoreCategory


APP_TITLE = "QuickMath"
GAME_DIRECTORY = Path(__file__).resolve().parent
SIDE_HEADING_HEIGHT = 32
OPERATION_LABELS = {
    Operation.ADDITION: "Addition",
    Operation.SUBTRACTION: "Subtraction",
    Operation.MULTIPLICATION: "Multiplication",
    Operation.DIVISION: "Division",
    Operation.SQUARE: "Squares",
    Operation.SQUARE_ROOT: "Square roots",
    Operation.REMAINDER: "Remainder",
    Operation.DELTA: "Discriminant (Δ)",
}
OPERATION_SYMBOLS = {
    Operation.ADDITION: "+",
    Operation.SUBTRACTION: "−",
    Operation.MULTIPLICATION: "×",
    Operation.DIVISION: "÷",
    Operation.SQUARE: "x²",
    Operation.SQUARE_ROOT: "√x",
    Operation.REMAINDER: "mod",
}
DIFFICULTY_LABELS = {Difficulty.EASY: "Easy", Difficulty.MEDIUM: "Medium", Difficulty.HARD: "Hard"}
CUSTOM_DIFFICULTY = "custom"
CUSTOM_DURATION = 0
CLASSIC_OPERATIONS = (
    Operation.ADDITION, Operation.SUBTRACTION, Operation.MULTIPLICATION, Operation.DIVISION,
)
RANGE_FIELDS = {
    Operation.ADDITION: (("addition_left", "First addend"), ("addition_right", "Second addend")),
    Operation.SUBTRACTION: (("subtraction_left", "Minuend"), ("subtraction_right", "Subtrahend")),
    Operation.MULTIPLICATION: (
        ("multiplication_left", "First factor"), ("multiplication_right", "Second factor"),
    ),
    Operation.DIVISION: (("division_divisor", "Divisor"), ("division_quotient", "Quotient")),
    Operation.SQUARE: (("square_max_result", "Square result"),),
    Operation.SQUARE_ROOT: (("square_root_result", "Square root value"),),
    Operation.REMAINDER: (("remainder_dividend", "Dividend"), ("remainder_divisor", "Divisor")),
    Operation.DELTA: (("delta_a", "Coefficient a"), ("delta_b", "Coefficient b"), ("delta_c", "Coefficient c")),
}
RANGE_MODEL_ERRORS = {
    "divisor range must exclude zero": (
        Operation.DIVISION, "division_divisor", "The divisor range must exclude zero.",
    ),
    "square result limit must be a positive integer": (
        Operation.SQUARE, "square_max_result", "The maximum square result must be positive.",
    ),
    "square root result range must be nonnegative": (
        Operation.SQUARE_ROOT, "square_root_result", "The square root value must be zero or greater.",
    ),
    "delta coefficient a range must exclude zero": (
        Operation.DELTA, "delta_a", "The range for coefficient a must exclude zero.",
    ),
    "remainder dividend must be nonnegative": (
        Operation.REMAINDER, "remainder_dividend", "The dividend must be zero or greater.",
    ),
    "remainder divisor must be positive": (
        Operation.REMAINDER, "remainder_divisor", "The divisor must be positive.",
    ),
}


def _divider() -> QFrame:
    line = QFrame(objectName="divider")
    line.setFixedHeight(1)
    return line


class _PresetInfo(QToolButton):
    def __init__(self, level: Difficulty) -> None:
        super().__init__(objectName="roundAction")
        self.setAccessibleName(f"{DIFFICULTY_LABELS[level]} information")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setFixedSize(32, 32)
        self.setIconSize(QSize(18, 18))

        ranges = LIMITS[level]
        lines = [f"{DIFFICULTY_LABELS[level]} ranges"]
        for operation in CLASSIC_OPERATIONS:
            limits = []
            for name, _ in RANGE_FIELDS[operation]:
                bounds = getattr(ranges, name)
                limits.append(f"{bounds.minimum}–{bounds.maximum}")
            left, right = limits
            if operation is Operation.DIVISION:
                expression = f"(a × b) ÷ a   ·   divisor a {left}, quotient b {right}"
            else:
                expression = f"({left}) {OPERATION_SYMBOLS[operation]} ({right})"
            lines.append(f"{OPERATION_LABELS[operation]}  ·  {expression}")
        self.setToolTip("\n".join(lines))
        self.clicked.connect(self._show_tooltip)

    def _show_tooltip(self) -> None:
        QToolTip.showText(self.mapToGlobal(QPoint(self.width() + 8, 0)), self.toolTip(), self)

    def focusInEvent(self, event: QFocusEvent) -> None:
        super().focusInEvent(event)
        if event.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason):
            self._show_tooltip()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        QToolTip.hideText()
        super().focusOutEvent(event)


class _RefreshButton(QToolButton):
    def __init__(self) -> None:
        super().__init__(objectName="leaderboardRefresh")
        self._rotation = QVariantAnimation(self)
        self._rotation.setStartValue(0.0)
        self._rotation.setEndValue(360.0)
        self._rotation.setDuration(420)
        self._rotation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._rotation.valueChanged.connect(lambda _: self.update())
        self._rotation.finished.connect(self.update)

    def spin(self) -> None:
        if self._rotation.state() == QAbstractAnimation.State.Stopped:
            self._rotation.start()
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        if self._rotation.state() != QAbstractAnimation.State.Running:
            super().paintEvent(event)
            return

        option = QStyleOptionToolButton()
        self.initStyleOption(option)
        option.icon = QIcon()
        option.state |= QStyle.StateFlag.State_Sunken
        painter = QStylePainter(self)
        painter.drawComplexControl(QStyle.ComplexControl.CC_ToolButton, option)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.translate(self.width() / 2, self.height() / 2)
        painter.rotate(self._rotation.currentValue())
        icon = self.icon().pixmap(self.iconSize(), self.devicePixelRatioF())
        size = icon.deviceIndependentSize()
        painter.drawPixmap(QPointF(-size.width() / 2, -size.height() / 2), icon)
        painter.end()


class _ThemeButton(QPushButton):
    def __init__(self) -> None:
        super().__init__(objectName="theme")
        self.setFixedSize(140, 37)
        self.setIconSize(QSize(22, 22))

    def paintEvent(self, _event: QPaintEvent) -> None:
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.icon = QIcon()
        option.text = ""
        painter = QStylePainter(self)
        painter.drawControl(QStyle.ControlElement.CE_PushButton, option)
        size = self.iconSize()
        self.icon().paint(painter, QRect(10, (self.height() - size.height()) // 2, size.width(), size.height()))
        painter.setPen(option.palette.buttonText().color())
        alignment = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        painter.drawText(QRect(42, 0, self.width() - 52, self.height()), alignment, self.text())
        painter.end()


class _LeaderboardPanel(QFrame):
    def __init__(self, appearance: Appearance, leaderboard: Leaderboard, settings: UserSettings) -> None:
        super().__init__(objectName="card")
        self._appearance = appearance
        self._leaderboard = leaderboard
        self._settings_store = settings
        self._category = settings.leaderboard_category

        self.heading = QWidget()
        self.heading.setFixedHeight(SIDE_HEADING_HEIGHT)
        title_row = QHBoxLayout(self.heading)
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(8)
        self._refresh_button = _RefreshButton()
        self._refresh_button.setAccessibleName("Refresh leaderboard")
        self._refresh_button.setToolTip("Refresh leaderboard")
        self._refresh_button.clicked.connect(self._refresh_clicked)
        self._filter_button = QToolButton(objectName="roundAction")
        self._filter_button.setAccessibleName("Leaderboard filters")
        self._filter_button.setToolTip("Leaderboard filters")
        self._filter_button.setMenu(self._filter_menu())
        self._filter_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        for button in (self._refresh_button, self._filter_button):
            button.setFixedSize(SIDE_HEADING_HEIGHT, SIDE_HEADING_HEIGHT)
            button.setIconSize(QSize(18, 18))
            button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        title_row.addWidget(self._refresh_button)
        title_row.addWidget(QLabel("Leaderboard", objectName="heading", alignment=Qt.AlignmentFlag.AlignCenter))
        title_row.addWidget(self._filter_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)
        self._filter_label = QLabel(objectName="leaderboardFilter")
        layout.addWidget(self._filter_label)

        self._content = QStackedWidget()
        self._scores = QTreeWidget(objectName="leaderboardScores")
        self._scores.setHeaderLabels(["Rank", "Name", "Score"])
        self._scores.setRootIsDecorated(False)
        self._scores.setIndentation(0)
        self._scores.setAlternatingRowColors(True)
        self._scores.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self._scores.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        header = self._scores.header()
        header.setStretchLastSection(False)
        header.setMinimumSectionSize(0)
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self._scores.headerItem().setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self._content.addWidget(self._scores)
        self._message = QLabel(objectName="leaderboardEmpty", alignment=Qt.AlignmentFlag.AlignCenter, wordWrap=True)
        self._content.addWidget(self._message)
        layout.addWidget(self._content, 1)
        self.refresh()

    def _filter_menu(self) -> QMenu:
        menu = QMenu(self._filter_button)
        self._add_filter_heading(menu, "Difficulty")
        difficulties = QActionGroup(menu)
        difficulties.setExclusive(True)
        for difficulty, label in DIFFICULTY_LABELS.items():
            action = menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(difficulty == self._category.difficulty)
            action.setData(difficulty.value)
            difficulties.addAction(action)
        difficulties.triggered.connect(self._select_difficulty)

        menu.addSeparator()
        self._add_filter_heading(menu, "Time")
        durations = QActionGroup(menu)
        durations.setExclusive(True)
        for seconds in ROUND_DURATIONS:
            action = menu.addAction(f"{seconds} s")
            action.setCheckable(True)
            action.setChecked(seconds == self._category.seconds)
            action.setData(seconds)
            durations.addAction(action)
        durations.triggered.connect(self._select_duration)
        return menu

    @staticmethod
    def _add_filter_heading(menu: QMenu, title: str) -> None:
        heading = QWidgetAction(menu)
        heading.setDefaultWidget(QLabel(title, objectName="menuHeading"))
        menu.addAction(heading)

    def _select_difficulty(self, action: QAction) -> None:
        self._set_category(replace(self._category, difficulty=Difficulty(action.data())))

    def _select_duration(self, action: QAction) -> None:
        self._set_category(replace(self._category, seconds=action.data()))

    def _set_category(self, category: ScoreCategory) -> None:
        self._category = category
        self._settings_store.remember_leaderboard_category(category)
        self.refresh()

    def update_theme_icons(self) -> None:
        self._refresh_button.setIcon(self._appearance.action_icon("refresh"))
        self._filter_button.setIcon(self._appearance.action_icon("settings"))

    def _refresh_clicked(self) -> None:
        self._refresh_button.spin()
        self.refresh()

    def refresh(self) -> None:
        label = DIFFICULTY_LABELS[self._category.difficulty]
        self._filter_label.setText(f"{label}  ·  {self._category.seconds} s")
        try:
            scores = self._leaderboard.top_scores(self._category)
        except (DatabaseError, OSError):
            self._message.setText("Could not load scores.")
            self._content.setCurrentWidget(self._message)
            return

        self._scores.clear()
        for rank, entry in enumerate(scores, start=1):
            row = QTreeWidgetItem([str(rank), entry.player_name or "—", str(entry.points)])
            if entry.player_name:
                row.setToolTip(1, f"<qt>{escape(entry.player_name)}</qt>")
            row.setTextAlignment(2, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._scores.addTopLevelItem(row)
        if scores:
            self._content.setCurrentWidget(self._scores)
            header = self._scores.header()
            header.resizeSection(0, 48)
            header.resizeSection(2, 60)
        else:
            self._message.setText("No scores yet.")
            self._content.setCurrentWidget(self._message)


class _Menu(QWidget):
    round_started = Signal(object, object)
    theme_requested = Signal()

    def __init__(
        self, appearance: Appearance, leaderboard: Leaderboard, settings: UserSettings,
    ) -> None:
        super().__init__()
        self._appearance = appearance
        self._settings_store = settings
        self._remembered_custom_time = settings.custom_time
        saved = settings.load_custom(DEFAULT_CUSTOM_RANGES)
        self._custom_operations, self._custom_ranges = saved or (CLASSIC_OPERATIONS, DEFAULT_CUSTOM_RANGES)
        self._info_buttons: list[_PresetInfo] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(0)
        self._theme_button = _ThemeButton()
        self._theme_button.clicked.connect(self.theme_requested.emit)
        layout.addWidget(self._theme_button, alignment=Qt.AlignmentFlag.AlignLeft)

        board = QWidget()
        columns = QGridLayout(board)
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setHorizontalSpacing(16)
        columns.setVerticalSpacing(30)
        columns.setRowStretch(1, 1)
        board.setFixedWidth(928)
        columns.setColumnMinimumWidth(0, 256)
        columns.setColumnMinimumWidth(1, 384)
        columns.setColumnMinimumWidth(2, 256)

        heading = QWidget()
        branding = QHBoxLayout(heading)
        branding.setContentsMargins(0, 0, 0, 0)
        branding.setSpacing(5)
        brand_logo = QLabel()
        brand_logo.setPixmap(appearance.logo.pixmap(QSize(64, 64), self.devicePixelRatioF()))
        branding.addWidget(brand_logo)
        branding.addWidget(QLabel(APP_TITLE, objectName="brand"))
        title_alignment = Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom
        self.leaderboard = _LeaderboardPanel(appearance, leaderboard, settings)
        columns.addWidget(self.leaderboard.heading, 0, 0, title_alignment)
        columns.addWidget(heading, 0, 1, title_alignment)
        profile_heading = QLabel("Profile", objectName="heading", alignment=Qt.AlignmentFlag.AlignCenter)
        profile_heading.setFixedHeight(SIDE_HEADING_HEIGHT)
        columns.addWidget(profile_heading, 0, 2, title_alignment)

        columns.addWidget(self.leaderboard, 1, 0)
        columns.addWidget(self._settings(), 1, 1)
        columns.addWidget(self._profile(), 1, 2)
        layout.addWidget(board, 1, Qt.AlignmentFlag.AlignHCenter)
        self.update_theme_icons()

    def _settings(self) -> QFrame:
        card = QFrame(objectName="card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        difficulty = QGroupBox("Difficulty")
        difficulty_layout = QGridLayout(difficulty)
        difficulty_layout.setContentsMargins(13, 12, 13, 12)
        difficulty_layout.setVerticalSpacing(6)
        difficulty_layout.setColumnStretch(0, 1)
        self._difficulty_group = QButtonGroup(self)
        self._difficulty_buttons: dict[Difficulty | str, QRadioButton] = {}
        for row, (level, label) in enumerate({**DIFFICULTY_LABELS, CUSTOM_DIFFICULTY: "Custom"}.items()):
            option = QRadioButton(label)
            option.setMinimumHeight(41)
            self._difficulty_group.addButton(option)
            self._difficulty_buttons[level] = option
            difficulty_layout.addWidget(option, row, 0)
        self._difficulty_buttons[Difficulty.EASY].setChecked(True)
        for row, level in enumerate(DIFFICULTY_LABELS):
            info = _PresetInfo(level)
            self._info_buttons.append(info)
            difficulty_layout.addWidget(info, row, 1, Qt.AlignmentFlag.AlignVCenter)
        self._custom_settings = QToolButton(objectName="roundAction")
        self._custom_settings.setFixedSize(32, 32)
        self._custom_settings.setIconSize(QSize(18, 18))
        self._custom_settings.setAccessibleName("Custom settings")
        self._custom_settings.setToolTip("Custom settings")
        self._custom_settings.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._custom_settings.clicked.connect(self._edit_custom)
        difficulty_layout.addWidget(self._custom_settings, len(DIFFICULTY_LABELS), 1, Qt.AlignmentFlag.AlignVCenter)
        layout.addWidget(difficulty)

        duration = QGroupBox("Time")
        duration_layout = QHBoxLayout(duration)
        duration_layout.setContentsMargins(13, 17, 13, 10)
        duration_layout.setSpacing(6)
        self._time_group = QButtonGroup(self)
        for seconds in ROUND_DURATIONS:
            option = QPushButton(f"{seconds} s", objectName="timeOption", checkable=True)
            option.setFixedHeight(35)
            option.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
            option.setChecked(seconds == 60)
            self._time_group.addButton(option, seconds)
            duration_layout.addWidget(option, 1)

        self._custom_time = QStackedWidget()
        self._custom_time.setFixedHeight(35)
        self._custom_time.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        custom_button = QPushButton("Custom", objectName="timeOption", checkable=True)
        self._time_group.addButton(custom_button, CUSTOM_DURATION)
        self._custom_time.addWidget(custom_button)
        time_input = QWidget()
        time_input_layout = QHBoxLayout(time_input)
        time_input_layout.setContentsMargins(0, 0, 0, 0)
        time_input_layout.setSpacing(4)
        self._seconds = QLineEdit(self._remembered_custom_time, alignment=Qt.AlignmentFlag.AlignCenter)
        self._seconds.setAccessibleName("Custom time in seconds")
        self._seconds.setFixedHeight(35)
        self._seconds.editingFinished.connect(self.remember_custom_time)
        time_input_layout.addWidget(self._seconds, 1)
        time_input_layout.addWidget(QLabel("s"))
        self._custom_time.addWidget(time_input)
        duration_layout.addWidget(self._custom_time, 1)
        layout.addWidget(duration)

        self.play_button = QPushButton("Play", objectName="play")
        self.play_button.setFixedHeight(54)
        self.play_button.clicked.connect(self._start_round)
        self._seconds.returnPressed.connect(self._start_round)
        layout.addWidget(self.play_button)
        self._error = QLabel(objectName="error", wordWrap=True)
        self._error.setMinimumHeight(30)
        layout.addWidget(self._error)
        layout.addStretch()
        self._difficulty_group.buttonClicked.connect(self._error.clear)
        self._time_group.idToggled.connect(self._time_changed)
        return card

    def _profile(self) -> QFrame:
        card = QFrame(objectName="card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(9)
        avatar = QFrame(objectName="avatar")
        avatar.setFixedSize(76, 76)
        layout.addWidget(avatar, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addSpacing(8)
        layout.addWidget(QLabel("Streak  —"))
        layout.addWidget(QLabel("XP"))
        experience = QProgressBar(value=0, textVisible=False)
        experience.setFixedHeight(17)
        layout.addWidget(experience)
        layout.addSpacing(6)
        layout.addWidget(_divider())
        layout.addSpacing(6)
        layout.addWidget(QLabel("High scores"))
        scores = QGridLayout()
        scores.setColumnStretch(0, 1)
        scores.setVerticalSpacing(12)
        for row, label in enumerate(DIFFICULTY_LABELS.values()):
            scores.addWidget(QLabel(label), row, 0)
            scores.addWidget(QLabel("—"), row, 1, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(scores)
        layout.addStretch()
        return card

    def update_theme_icons(self) -> None:
        self._theme_button.setText(self._appearance.switch_label)
        self._theme_button.setIcon(self._appearance.switch_icon)
        self.leaderboard.update_theme_icons()
        for button in self._info_buttons:
            button.setIcon(self._appearance.action_icon("info"))
        self._custom_settings.setIcon(self._appearance.action_icon("settings"))

    def _time_changed(self, seconds: int, checked: bool) -> None:
        if not checked:
            return
        custom = seconds == CUSTOM_DURATION
        self._custom_time.setCurrentIndex(int(custom))
        if custom:
            self._seconds.setFocus()
        self._error.clear()

    def _edit_custom(self) -> None:
        self._difficulty_buttons[CUSTOM_DIFFICULTY].setChecked(True)
        self._error.clear()
        dialog = _CustomDialog(self, self._custom_operations, self._custom_ranges)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            self._custom_operations, self._custom_ranges = dialog.operations, dialog.ranges
            if not self._settings_store.save_custom(self._custom_operations, self._custom_ranges):
                self._error.setText("Could not save your Custom settings.")
        dialog.deleteLater()

    def remember_custom_time(self) -> None:
        text = self._seconds.text()
        if text != self._remembered_custom_time and self._settings_store.remember_custom_time(text):
            self._remembered_custom_time = text

    def _start_round(self) -> None:
        preset_seconds = self._time_group.checkedId()
        seconds = preset_seconds
        if preset_seconds == CUSTOM_DURATION:
            try:
                seconds = int(self._seconds.text())
            except ValueError:
                self._error.setText("Enter a positive whole number of seconds.")
                self._seconds.setFocus()
                return
        level = next(level for level, option in self._difficulty_buttons.items() if option.isChecked())
        if level == CUSTOM_DIFFICULTY:
            operations, difficulty = self._custom_operations, self._custom_ranges
        else:
            operations, difficulty = CLASSIC_OPERATIONS, Difficulty(level)
        try:
            game_round = GameRound(operations, difficulty, seconds, start_immediately=False)
        except ValueError as error:
            self._error.setText(f"{str(error).capitalize()}.")
            if preset_seconds == CUSTOM_DURATION:
                self._seconds.setFocus()
            return
        category = None
        if isinstance(difficulty, Difficulty) and preset_seconds in ROUND_DURATIONS:
            category = ScoreCategory(difficulty, preset_seconds)
        if preset_seconds == CUSTOM_DURATION:
            self.remember_custom_time()
        self._error.clear()
        self.round_started.emit(game_round, category)


class _CustomDialog(QDialog):
    def __init__(self, parent: QWidget, operations: tuple[Operation, ...], ranges: ProblemRanges) -> None:
        super().__init__(parent)
        self.setWindowTitle("Custom difficulty")
        self.setMinimumWidth(420)
        self.operations = operations
        self.ranges = ranges
        self._selected: dict[Operation, QCheckBox] = {}
        self._fields: dict[str, tuple[QLineEdit, ...]] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        group = QGroupBox("Operations")
        options = QGridLayout(group)
        options.setContentsMargins(13, 17, 13, 10)
        for index, (operation, label) in enumerate(OPERATION_LABELS.items()):
            symbol = OPERATION_SYMBOLS.get(operation)
            checkbox = QCheckBox(f"{label} ({symbol})" if symbol else label)
            checkbox.setChecked(operation in operations)
            options.addWidget(checkbox, index // 2, index % 2)
            self._selected[operation] = checkbox
        layout.addWidget(group)

        self._operation = QComboBox()
        self._operation.addItems(list(OPERATION_LABELS.values()))
        label = QLabel("Ranges for")
        label.setBuddy(self._operation)
        layout.addWidget(label)
        layout.addWidget(self._operation)
        self._pages = QStackedWidget()
        for operation, fields in RANGE_FIELDS.items():
            page = QWidget()
            form = QGridLayout(page)
            form.setContentsMargins(0, 0, 0, 0)
            form.setColumnStretch(0, 1)
            if operation is not Operation.SQUARE:
                form.addWidget(QLabel("Minimum"), 0, 1)
            form.addWidget(QLabel("Maximum"), 0, 2)
            for row, (name, field_label) in enumerate(fields, start=1):
                value = getattr(ranges, name)
                bounds = (value.minimum, value.maximum) if isinstance(value, IntRange) else (value,)
                inputs = tuple(QLineEdit(str(bound)) for bound in bounds)
                self._fields[name] = inputs
                form.addWidget(QLabel(field_label), row, 0)
                for column, entry in enumerate(inputs, start=3 - len(inputs)):
                    entry.setFixedWidth(90)
                    bound_label = "Minimum" if column == 1 else "Maximum"
                    entry.setAccessibleName(f"{field_label} {bound_label.lower()}")
                    form.addWidget(entry, row, column)
            form.setRowStretch(form.rowCount(), 1)
            self._pages.addWidget(page)
        layout.addWidget(self._pages)

        self._error = QLabel(objectName="error", wordWrap=True)
        self._error.setMinimumHeight(24)
        layout.addWidget(self._error)
        self._operation.currentIndexChanged.connect(self._pages.setCurrentIndex)
        self._operation.currentIndexChanged.connect(self._error.clear)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        apply = buttons.addButton("Apply", QDialogButtonBox.ButtonRole.AcceptRole)
        apply.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        next(iter(self._selected.values())).setFocus()

    def _field_error(self, operation: Operation, name: str, message: str) -> None:
        self._operation.setCurrentIndex(tuple(OPERATION_LABELS).index(operation))
        self._fields[name][0].setFocus()
        self._error.setText(message)

    def accept(self) -> None:
        operations = tuple(operation for operation, option in self._selected.items() if option.isChecked())
        if not operations:
            next(iter(self._selected.values())).setFocus()
            self._error.setText("Choose at least one operation.")
            return
        updates: dict[str, IntRange | int] = {}
        for operation, fields in RANGE_FIELDS.items():
            for name, label in fields:
                try:
                    bounds = tuple(int(entry.text()) for entry in self._fields[name])
                except ValueError:
                    self._field_error(operation, name, f"Enter whole numbers for {label.lower()}.")
                    return
                try:
                    updates[name] = IntRange(*bounds) if len(bounds) == 2 else bounds[0]
                except ValueError:
                    self._field_error(operation, name, f"The minimum exceeds the maximum for {label.lower()}.")
                    return
        try:
            ranges = replace(self.ranges, **updates)
        except ValueError as error:
            details = RANGE_MODEL_ERRORS.get(str(error))
            if details is None:
                self._operation.setFocus()
                self._error.setText("Check the ranges and try again.")
            else:
                self._field_error(*details)
            return
        self.operations, self.ranges = operations, ranges
        super().accept()


class _RoundView(QWidget):
    completed = Signal(object, object)
    exit_requested = Signal()

    def __init__(self, game_round: GameRound, category: ScoreCategory | None, exit_icon: QIcon) -> None:
        super().__init__()
        self._round = game_round
        self._category = category
        self._painted_ms: int | None = None
        self._timer = QTimer(self, interval=1, timerType=Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._update_timer)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(0)
        centered = Qt.AlignmentFlag.AlignHCenter

        hud = QHBoxLayout()
        hud.setSpacing(8)
        hud.addWidget(QLabel("Time left:", objectName="roundTimer"))
        self._time_value = self._countdown_value()
        hud.addWidget(self._time_value)
        hud.addStretch()
        self._score = QLabel(objectName="roundScore", alignment=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        hud.addWidget(self._score)
        layout.addLayout(hud)
        layout.addStretch(2)

        problem_size = QSize(350, 70)
        self._prompt = QLabel(objectName="roundPrompt", alignment=Qt.AlignmentFlag.AlignCenter, wordWrap=True)
        self._prompt.setFixedSize(problem_size)
        layout.addWidget(self._prompt, alignment=centered)
        layout.addSpacing(32)
        self._entry = QLineEdit(
            objectName="roundAnswer", placeholderText="Answer", alignment=Qt.AlignmentFlag.AlignCenter,
        )
        self._entry.setAccessibleName("Answer")
        self._entry.setFixedSize(problem_size)
        self._entry.setReadOnly(True)
        self._entry.textChanged.connect(self._answer_changed)
        layout.addWidget(self._entry, alignment=centered)
        layout.addStretch(3)

        exit_button = QPushButton("Exit Round", objectName="exitRound")
        exit_button.setFixedSize(520, 104)
        exit_button.setIcon(exit_icon)
        exit_button.setIconSize(QSize(40, 32))
        exit_button.clicked.connect(self.exit_requested.emit)
        layout.addWidget(exit_button, alignment=centered)
        self._show_problem()
        self._update_timer()

    def _countdown_value(self) -> QLabel:
        value = QLabel(alignment=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        value.setAccessibleName("Time left in seconds")
        font = value.font()
        font.setPixelSize(24)
        font.setWeight(QFont.Weight.DemiBold)
        font.setFeature(QFont.Tag.fromString("tnum"), 1)
        metrics = QFontMetrics(font)
        if len({metrics.horizontalAdvance(str(digit)) for digit in range(10)}) != 1:
            font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
            font.setPixelSize(24)
            metrics = QFontMetrics(font)
        value.setFont(font)
        digits = len(str(ceil(self._round.remaining_seconds)))
        self._scientific_time = digits > 12
        sample = "0.000e+000 s" if self._scientific_time else "0" * digits + ".000 s"
        value.setFixedWidth(metrics.horizontalAdvance(sample) + 2)
        return value

    def start(self) -> None:
        self._align_answer("")
        self._entry.setReadOnly(False)
        self._entry.setFocus()
        self._round.start()
        self._timer.start()
        self._update_timer()

    def stop(self) -> None:
        self._timer.stop()

    def _show_problem(self) -> None:
        problem = self._round.current_problem
        if problem is not None:
            font = self._prompt.font()
            font.setBold(True)
            font.setPixelSize(34)
            width = QFontMetrics(font).horizontalAdvance(problem.prompt)
            available = self._prompt.width() - 24
            if width > available:
                font.setPixelSize(max(16, 34 * available // width))
            self._prompt.setFont(font)
            self._prompt.setText(problem.prompt)
        self._score.setText(f"Score: {self._round.score}")

    def _answer_changed(self, answer: str) -> None:
        if bool(answer) != bool(self._entry.alignment() & Qt.AlignmentFlag.AlignHCenter):
            self._align_answer(answer)
        if answer and self._round.submit_answer(answer):
            self._entry.clear()
            self._show_problem()

    def _align_answer(self, answer: str) -> None:
        if answer:
            self._entry.setTextMargins(0, 0, 0, 0)
            self._entry.setAlignment(Qt.AlignmentFlag.AlignCenter)
            return

        # Qt hides centered placeholder text when the field has focus.
        option = QStyleOptionFrame()
        self._entry.initStyleOption(option)
        area = self._entry.style().subElementRect(QStyle.SubElement.SE_LineEditContents, option, self._entry)
        hint_width = self._entry.fontMetrics().horizontalAdvance(self._entry.placeholderText())
        self._entry.setTextMargins(max(0, (area.width() - hint_width) // 2), 0, 0, 0)
        self._entry.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)

    def _update_timer(self) -> None:
        seconds = self._round.remaining_seconds
        if seconds <= 0:
            self.stop()
            self._time_value.setText("0.000 s")
            self._entry.setReadOnly(True)
            self.completed.emit(self._round, self._category)
            return

        whole = int(seconds)
        remaining_ms = max(1, whole * 1000 + round((seconds - whole) * 1000))
        # Check the deadline every millisecond and limit text paints to the display refresh rate.
        if self._painted_ms is not None and self._painted_ms - remaining_ms < 16:
            return
        self._painted_ms = remaining_ms
        if self._scientific_time:
            self._time_value.setText(f"{seconds:.3e} s")
        else:
            whole, fraction = divmod(remaining_ms, 1000)
            self._time_value.setText(f"{whole}.{fraction:03d} s")


class _ResultsView(QWidget):
    back_requested = Signal()

    def __init__(
        self, game_round: GameRound, back_icon: QIcon, *, submit_score: Callable[[str], None] | None,
    ) -> None:
        super().__init__()
        self._name_input: QLineEdit | None = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(14)
        centered = Qt.AlignmentFlag.AlignHCenter
        layout.addWidget(QLabel("Round results", objectName="resultsHeading"), alignment=centered)

        card = QFrame(objectName="card")
        card.setFixedWidth(460)
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(18, 16, 18, 16)
        card_layout.setSpacing(12)
        summary = QHBoxLayout()
        summary.addWidget(QLabel(f"Total score: {game_round.score}", objectName="resultsScore"))
        summary.addStretch()
        seconds = game_round.duration_seconds
        time = str(seconds) if seconds < 1_000_000_000 else f"{float(seconds):.3g}"
        summary.addWidget(QLabel(f"Time: {time} s", objectName="resultsTime"))
        card_layout.addLayout(summary)
        card_layout.addWidget(_divider())

        scores = QGridLayout()
        scores.setHorizontalSpacing(18)
        scores.setVerticalSpacing(9)
        scores.setColumnStretch(0, 1)
        scores.addWidget(QLabel("Operation", objectName="resultsColumn"), 0, 0)
        scores.addWidget(QLabel("Solved", objectName="resultsColumn"), 0, 1, centered)
        scores.addWidget(QLabel("Points", objectName="resultsColumn"), 0, 2, centered)
        for row, (operation, solved) in enumerate(game_round.solved_by_operation.items(), start=1):
            scores.addWidget(QLabel(OPERATION_LABELS[operation]), row, 0)
            scores.addWidget(QLabel(str(solved)), row, 1, centered)
            scores.addWidget(QLabel(str(solved)), row, 2, centered)
        card_layout.addLayout(scores)
        card_layout.addStretch()
        if submit_score is not None:
            self._add_score_form(card_layout, submit_score)
        layout.addWidget(card, 1, centered)

        self.back_button = QPushButton("Back to main menu", objectName="backToMenu")
        self.back_button.setFixedSize(520, 88)
        self.back_button.setIcon(back_icon)
        self.back_button.setIconSize(QSize(40, 32))
        self.back_button.clicked.connect(self.back_requested.emit)
        layout.addWidget(self.back_button, alignment=centered)

    def focus_default(self) -> None:
        (self._name_input if self._name_input is not None else self.back_button).setFocus()

    def _add_score_form(self, layout: QVBoxLayout, submit_score: Callable[[str], None]) -> None:
        layout.addWidget(_divider())
        label = QLabel("Enter your name for the leaderboard")
        name = QLineEdit(placeholderText="Your name")
        self._name_input = name
        label.setBuddy(name)
        layout.addWidget(label)
        submit = QPushButton("Submit to leaderboard")
        controls = QHBoxLayout()
        controls.addWidget(name, 1)
        controls.addWidget(submit)
        layout.addLayout(controls)
        status = QStackedWidget()
        error = QLabel(objectName="error", wordWrap=True)
        saved = QLabel("Score saved.")
        status.addWidget(error)
        status.addWidget(saved)
        status.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        status.setMinimumHeight(18)
        layout.addWidget(status)

        def save() -> None:
            if not submit.isEnabled():
                return
            player_name = name.text().strip()
            if not player_name:
                error.setText("Please enter your name")
                name.setFocus()
                return
            submit.setEnabled(False)
            try:
                submit_score(player_name)
            except (DatabaseError, OSError):
                error.setText("Could not save this score. Try again.")
                submit.setEnabled(True)
            else:
                name.setReadOnly(True)
                status.setCurrentWidget(saved)

        name.textChanged.connect(lambda _: error.clear())
        name.returnPressed.connect(save)
        submit.clicked.connect(save)


class QuickMath(QMainWindow):
    def __init__(
        self, app: QApplication, leaderboard: Leaderboard | None = None, *, settings_path: Path | None = None,
    ) -> None:
        super().__init__()
        if leaderboard is None:
            leaderboard = Leaderboard(GAME_DIRECTORY / "leaderboard.sqlite3")
        self._leaderboard = leaderboard
        self._settings_store = UserSettings(settings_path or GAME_DIRECTORY / "settings.ini")
        self._appearance = Appearance(app, self._settings_store.theme)
        self._transition: QSequentialAnimationGroup | None = None
        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(app.windowIcon())
        self.setMinimumSize(976, 600)
        self.resize(1040, 640)

        self._pages = QStackedWidget()
        self.setCentralWidget(self._pages)
        self._menu = _Menu(self._appearance, leaderboard, self._settings_store)
        self._menu.round_started.connect(self._show_round)
        self._menu.theme_requested.connect(self._toggle_theme)
        self._pages.addWidget(self._menu)

        fullscreen = QShortcut(QKeySequence(Qt.Key.Key_F11), self)
        fullscreen.activated.connect(self._toggle_fullscreen)
        escape = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        escape.activated.connect(self._leave_fullscreen)

    def _toggle_theme(self) -> None:
        self.setUpdatesEnabled(False)
        try:
            mode = self._appearance.toggle()
            self._menu.update_theme_icons()
        finally:
            self.setUpdatesEnabled(True)
        self._settings_store.remember_theme(mode)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._transition is not None:
            self._transition.stop()
        view = self._pages.currentWidget()
        if isinstance(view, _RoundView):
            view.stop()
        self._menu.remember_custom_time()
        if not self._settings_store.sync():
            print("Could not save your preferences.", file=sys.stderr)
        super().closeEvent(event)

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _leave_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()

    def _set_page(self, page: QWidget, ready: Callable[[], None]) -> None:
        previous = self._pages.currentWidget()
        if isinstance(previous, _RoundView):
            previous.stop()
        if page is not self._menu:
            self._pages.addWidget(page)
        self._pages.setFocus(Qt.FocusReason.OtherFocusReason)
        previous.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        page.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

        outgoing = QGraphicsOpacityEffect(previous)
        outgoing.setOpacity(1)
        previous.setGraphicsEffect(outgoing)
        incoming = QGraphicsOpacityEffect(page)
        incoming.setOpacity(0)
        page.setGraphicsEffect(incoming)

        transition = QSequentialAnimationGroup(self)
        self._transition = transition
        fade_out = QPropertyAnimation(outgoing, b"opacity", duration=90, startValue=1.0, endValue=0.0)
        fade_out.setEasingCurve(QEasingCurve.Type.InOutSine)
        fade_out.finished.connect(lambda: self._pages.setCurrentWidget(page))
        transition.addAnimation(fade_out)
        transition.addPause(35)
        fade_in = QPropertyAnimation(incoming, b"opacity", duration=110, startValue=0.0, endValue=1.0)
        fade_in.setEasingCurve(QEasingCurve.Type.InOutSine)
        transition.addAnimation(fade_in)

        def finish() -> None:
            for widget in (previous, page):
                widget.setGraphicsEffect(None)
                widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
            if previous is not self._menu:
                self._pages.removeWidget(previous)
                previous.deleteLater()
            self._transition = None
            transition.deleteLater()
            ready()

        transition.finished.connect(finish)
        transition.start()

    def _show_round(self, game_round: GameRound, category: ScoreCategory | None) -> None:
        if self._transition is not None:
            return
        view = _RoundView(game_round, category, self._appearance.exit_icon)
        view.completed.connect(self._show_results)
        view.exit_requested.connect(self._show_menu)
        self._set_page(view, view.start)

    def _show_results(self, game_round: GameRound, category: ScoreCategory | None) -> None:
        if self._transition is not None:
            return
        submit_score = None
        if category is not None:
            submit_score = partial(self._leaderboard.record, category, game_round.score, submission_id=uuid4().hex)
        results = _ResultsView(game_round, self._appearance.exit_icon, submit_score=submit_score)
        results.back_requested.connect(self._show_menu)
        self._set_page(results, results.focus_default)

    def _show_menu(self) -> None:
        if self._transition is not None or self._pages.currentWidget() is self._menu:
            return
        self._menu.leaderboard.refresh()
        self._set_page(self._menu, self._menu.play_button.setFocus)


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    window = QuickMath(app)
    window.show()
    sys.exit(app.exec())
