import sys
from dataclasses import replace
from math import ceil

from PySide6.QtCore import QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QFocusEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QFrame, QGridLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMainWindow,
    QProgressBar, QPushButton, QRadioButton, QSizePolicy, QStackedWidget, QToolButton, QToolTip,
    QVBoxLayout, QWidget,
)

from appearance import Appearance
from game import LIMITS, ROUND_DURATIONS, Difficulty, GameRound, IntRange, Operation, ProblemRanges


APP_TITLE = "QuickMath"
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
        lines = []
        for operation in CLASSIC_OPERATIONS:
            fields = []
            for name, label in RANGE_FIELDS[operation]:
                bounds = getattr(ranges, name)
                fields.append(f"{label.lower()} {bounds.minimum} to {bounds.maximum}")
            lines.append(f"{OPERATION_LABELS[operation]}  ·  {', '.join(fields)}")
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


class _Menu(QWidget):
    round_started = Signal(object)
    theme_requested = Signal()

    def __init__(self, appearance: Appearance) -> None:
        super().__init__()
        self._appearance = appearance
        self._custom_operations = CLASSIC_OPERATIONS
        self._custom_ranges = LIMITS[Difficulty.EASY]
        self._info_buttons: list[_PresetInfo] = []

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(0)
        self._theme_button = QPushButton(objectName="theme")
        self._theme_button.setFixedSize(140, 37)
        self._theme_button.setIconSize(QSize(22, 22))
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
        columns.addWidget(QLabel("Leaderboard", objectName="heading"), 0, 0, title_alignment)
        columns.addWidget(heading, 0, 1, title_alignment)
        columns.addWidget(QLabel("Profile", objectName="heading"), 0, 2, title_alignment)

        columns.addWidget(self._leaderboard(), 1, 0)
        columns.addWidget(self._settings(), 1, 1)
        columns.addWidget(self._profile(), 1, 2)
        layout.addWidget(board, 1, Qt.AlignmentFlag.AlignHCenter)
        self.update_theme_icons()

    def _leaderboard(self) -> QFrame:
        card = QFrame(objectName="card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(8)
        for label, options in (
            ("Difficulty", DIFFICULTY_LABELS.values()), ("Time", (f"{seconds} s" for seconds in ROUND_DURATIONS)),
        ):
            layout.addWidget(QLabel(label))
            row = QHBoxLayout()
            for option in options:
                button = QPushButton(option)
                button.setEnabled(False)
                row.addWidget(button, 1)
            layout.addLayout(row)
            layout.addSpacing(6)
        layout.addWidget(_divider())
        layout.addStretch()
        return card

    def _settings(self) -> QFrame:
        card = QFrame(objectName="card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)

        difficulty = QGroupBox("Difficulty")
        difficulty_layout = QGridLayout(difficulty)
        difficulty_layout.setContentsMargins(13, 23, 13, 12)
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
        self._seconds = QLineEdit("90", alignment=Qt.AlignmentFlag.AlignCenter)
        self._seconds.setAccessibleName("Custom time in seconds")
        self._seconds.setFixedHeight(35)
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
        dialog.deleteLater()

    def _start_round(self) -> None:
        seconds = self._time_group.checkedId()
        if seconds == CUSTOM_DURATION:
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
            game_round = GameRound(operations, difficulty, seconds)
        except ValueError as error:
            self._error.setText(f"{str(error).capitalize()}.")
            if self._time_group.checkedId() == CUSTOM_DURATION:
                self._seconds.setFocus()
            return
        self._error.clear()
        self.round_started.emit(game_round)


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
            checkbox = QCheckBox(label)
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
    completed = Signal(object)
    exit_requested = Signal()

    def __init__(self, game_round: GameRound) -> None:
        super().__init__()
        self._round = game_round
        self._timer = QTimer(self, interval=100)
        self._timer.timeout.connect(self._update_timer)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        status = QHBoxLayout()
        self._time = QLabel()
        self._score = QLabel()
        status.addWidget(self._time)
        status.addStretch()
        status.addWidget(self._score)
        layout.addLayout(status)
        layout.addStretch()

        self._prompt = QLabel(objectName="problem", alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self._prompt)
        layout.addSpacing(12)
        self._entry = QLineEdit(alignment=Qt.AlignmentFlag.AlignCenter)
        self._entry.setFixedWidth(174)
        self._entry.textChanged.connect(self._answer_changed)
        answer_label = QLabel("Answer")
        answer_label.setBuddy(self._entry)
        layout.addWidget(answer_label, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self._entry, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        exit_button = QPushButton("Exit round")
        exit_button.clicked.connect(self.exit_requested.emit)
        layout.addWidget(exit_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        self._show_problem()

    def start(self) -> None:
        self._entry.setFocus()
        self._timer.start()
        self._update_timer()

    def stop(self) -> None:
        self._timer.stop()

    def _show_problem(self) -> None:
        problem = self._round.current_problem
        if problem is not None:
            self._prompt.setText(f"{problem.prompt} =")
        self._score.setText(f"Score  {self._round.score}")

    def _answer_changed(self, answer: str) -> None:
        if answer and self._round.submit_answer(answer):
            self._entry.clear()
            self._show_problem()

    def _update_timer(self) -> None:
        seconds = ceil(self._round.remaining_seconds)
        if seconds > 0:
            self._time.setText(f"Time  {seconds} s")
        else:
            self.stop()
            self.completed.emit(self._round)


class _ResultsView(QWidget):
    back_requested = Signal()

    def __init__(self, game_round: GameRound) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.addWidget(QLabel("Round results", objectName="heading"))
        layout.addWidget(QLabel(f"Total score  {game_round.score}", objectName="problem"))
        layout.addSpacing(6)
        scores = QGridLayout()
        scores.setHorizontalSpacing(24)
        scores.setColumnStretch(0, 1)
        scores.addWidget(QLabel("Operation"), 0, 0)
        scores.addWidget(QLabel("Solved"), 0, 1, Qt.AlignmentFlag.AlignRight)
        scores.addWidget(QLabel("Points"), 0, 2, Qt.AlignmentFlag.AlignRight)
        scores.addWidget(_divider(), 1, 0, 1, 3)
        for row, (operation, solved) in enumerate(game_round.solved_by_operation.items(), start=2):
            scores.addWidget(QLabel(OPERATION_LABELS[operation]), row, 0)
            scores.addWidget(QLabel(str(solved)), row, 1, Qt.AlignmentFlag.AlignRight)
            scores.addWidget(QLabel(str(solved)), row, 2, Qt.AlignmentFlag.AlignRight)
        layout.addLayout(scores)
        layout.addStretch()
        self.back_button = QPushButton("Back to settings")
        self.back_button.clicked.connect(self.back_requested.emit)
        layout.addWidget(self.back_button, alignment=Qt.AlignmentFlag.AlignRight)


class QuickMath(QMainWindow):
    def __init__(self, app: QApplication) -> None:
        super().__init__()
        self._appearance = Appearance(app)
        self.setWindowTitle(APP_TITLE)
        self.setWindowIcon(app.windowIcon())
        self.setMinimumSize(976, 600)
        self.resize(1040, 640)

        self._pages = QStackedWidget()
        self.setCentralWidget(self._pages)
        self._menu = _Menu(self._appearance)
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
            self._appearance.toggle()
            self._menu.update_theme_icons()
        finally:
            self.setUpdatesEnabled(True)

    def _toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _leave_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()

    def _set_page(self, page: QWidget) -> None:
        previous = self._pages.currentWidget()
        if isinstance(previous, _RoundView):
            previous.stop()
        if page is not self._menu:
            self._pages.addWidget(page)
        self._pages.setCurrentWidget(page)
        if previous is not self._menu:
            self._pages.removeWidget(previous)
            previous.deleteLater()

    def _show_round(self, game_round: GameRound) -> None:
        view = _RoundView(game_round)
        view.completed.connect(self._show_results)
        view.exit_requested.connect(self._show_menu)
        self._set_page(view)
        view.start()

    def _show_results(self, game_round: GameRound) -> None:
        results = _ResultsView(game_round)
        results.back_requested.connect(self._show_menu)
        self._set_page(results)
        results.back_button.setFocus()

    def _show_menu(self) -> None:
        self._set_page(self._menu)
        self._menu.play_button.setFocus()


def main() -> None:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    window = QuickMath(app)
    window.show()
    sys.exit(app.exec())
