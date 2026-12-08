import tkinter as tk
from collections.abc import Callable
from dataclasses import replace
from math import ceil
from tkinter import simpledialog, ttk

from game import LIMITS, ROUND_DURATIONS, Difficulty, GameRound, IntRange, Operation, ProblemRanges


APP_TITLE = "quickMath"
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
DIFFICULTY_LABELS = {
    Difficulty.EASY: "Easy",
    Difficulty.MEDIUM: "Medium",
    Difficulty.HARD: "Hard",
}
CUSTOM_DIFFICULTY = "custom"
CUSTOM_DURATION = 0
CLASSIC_OPERATIONS = (
    Operation.ADDITION,
    Operation.SUBTRACTION,
    Operation.MULTIPLICATION,
    Operation.DIVISION,
)
RANGE_FIELDS = {
    Operation.ADDITION: (("addition_left", "First addend"), ("addition_right", "Second addend")),
    Operation.SUBTRACTION: (("subtraction_left", "Minuend"), ("subtraction_right", "Subtrahend")),
    Operation.MULTIPLICATION: (
        ("multiplication_left", "First factor"),
        ("multiplication_right", "Second factor"),
    ),
    Operation.DIVISION: (("division_divisor", "Divisor"), ("division_quotient", "Quotient")),
    Operation.SQUARE: (("square_max_result", "Square result"),),
    Operation.SQUARE_ROOT: (("square_root_result", "Square root value"),),
    Operation.REMAINDER: (("remainder_dividend", "Dividend"), ("remainder_divisor", "Divisor")),
    Operation.DELTA: (
        ("delta_a", "Coefficient a"),
        ("delta_b", "Coefficient b"),
        ("delta_c", "Coefficient c"),
    ),
}
RANGE_MODEL_ERRORS = {
    "divisor range must exclude zero": (
        Operation.DIVISION,
        "division_divisor",
        "The divisor range must exclude zero.",
    ),
    "square result limit must be a positive integer": (
        Operation.SQUARE,
        "square_max_result",
        "The maximum square result must be positive.",
    ),
    "square root result range must be nonnegative": (
        Operation.SQUARE_ROOT,
        "square_root_result",
        "The square root value must be zero or greater.",
    ),
    "delta coefficient a range must exclude zero": (
        Operation.DELTA,
        "delta_a",
        "The range for coefficient a must exclude zero.",
    ),
    "remainder dividend must be nonnegative": (
        Operation.REMAINDER,
        "remainder_dividend",
        "The dividend must be zero or greater.",
    ),
    "remainder divisor must be positive": (
        Operation.REMAINDER,
        "remainder_divisor",
        "The divisor must be positive.",
    ),
}


class QuickMath(ttk.Frame):
    def __init__(self, parent: tk.Tk) -> None:
        super().__init__(parent, padding=24)
        self._difficulty = tk.StringVar(self, value=Difficulty.EASY)
        self._custom_operations = CLASSIC_OPERATIONS
        self._custom_ranges = LIMITS[Difficulty.EASY]
        self._duration = tk.IntVar(self, value=60)
        self._custom_duration = tk.StringVar(self, value="90")
        self._error = tk.StringVar(self)

        self._settings = ttk.Frame(self)
        theme_button = ttk.Button(self._settings, text="Light / Dark")
        theme_button.state(["disabled"])
        theme_button.pack(anchor="nw")

        layout = ttk.Frame(self._settings)
        layout.pack()
        layout.columnconfigure(0, minsize=272)
        layout.columnconfigure(1, minsize=384)
        layout.columnconfigure(2, minsize=224)
        ttk.Label(layout, text="Leaderboard", style="Heading.TLabel").grid(
            row=0, column=0, sticky="s", padx=(0, 16), pady=(8, 24)
        )
        ttk.Label(layout, text=APP_TITLE, style="Title.TLabel").grid(
            row=0, column=1, pady=(8, 24)
        )
        ttk.Label(layout, text="Profile", style="Heading.TLabel").grid(
            row=0, column=2, sticky="s", padx=(16, 0), pady=(8, 24)
        )

        leaderboard = ttk.Frame(layout, padding=16, borderwidth=1, relief="solid")
        leaderboard.grid(row=1, column=0, sticky="nsew", padx=(0, 16))
        preset_durations = {seconds: f"{seconds} s" for seconds in ROUND_DURATIONS}
        filter_options = (
            ("Difficulty", DIFFICULTY_LABELS.values()),
            ("Time", preset_durations.values()),
        )
        for label, options in filter_options:
            ttk.Label(leaderboard, text=label).pack(anchor="w")
            filter_row = ttk.Frame(leaderboard)
            filter_row.pack(fill="x", pady=(4, 12))
            for column, option in enumerate(options):
                filter_row.columnconfigure(column, weight=1, uniform="filters")
                button = ttk.Button(filter_row, text=option, width=0)
                button.state(["disabled"])
                button.grid(row=0, column=column, sticky="ew", padx=2)
        ttk.Separator(leaderboard).pack(fill="x")

        menu = ttk.Frame(layout, padding=16, borderwidth=1, relief="solid")
        menu.grid(row=1, column=1, sticky="nsew")

        difficulty = ttk.LabelFrame(menu, text="Difficulty", padding=(12, 8))
        difficulty.pack(fill="x", pady=(0, 16))
        difficulty.columnconfigure(0, weight=1)
        for row, (level, label) in enumerate(DIFFICULTY_LABELS.items()):
            ttk.Radiobutton(
                difficulty, text=label, variable=self._difficulty, value=level,
                command=self._clear_error, style="Difficulty.TRadiobutton",
            ).grid(row=row, column=0, sticky="ew", pady=3)
            _PresetInfoButton(difficulty, level).grid(row=row, column=1, sticky="e", pady=3)

        custom_row = len(DIFFICULTY_LABELS)
        ttk.Radiobutton(
            difficulty, text="Custom", variable=self._difficulty, value=CUSTOM_DIFFICULTY,
            command=self._clear_error, style="Difficulty.TRadiobutton",
        ).grid(row=custom_row, column=0, sticky="ew", pady=3)
        ttk.Button(
            difficulty, text="⚙", width=3, command=self._edit_custom, style="MenuIcon.TButton",
        ).grid(row=custom_row, column=1, sticky="e", pady=3)

        duration = ttk.LabelFrame(menu, text="Time", padding=(12, 8))
        duration.pack(fill="x", pady=(0, 16))
        durations = {**preset_durations, CUSTOM_DURATION: "Custom"}
        for column, (seconds, label) in enumerate(durations.items()):
            duration.columnconfigure(column, weight=1)
            ttk.Radiobutton(
                duration, text=label, variable=self._duration, value=seconds,
                command=self._refresh_duration_input,
            ).grid(row=0, column=column, sticky="w")
        self._duration_input = ttk.Frame(duration, padding=(8, 0, 0, 0))
        self._duration_entry = ttk.Entry(
            self._duration_input, textvariable=self._custom_duration, width=8, justify="right"
        )
        self._duration_entry.pack(side="left")
        ttk.Label(self._duration_input, text="s").pack(side="left", padx=(4, 0))
        custom_duration_column = len(durations)
        self._duration_input.grid(row=0, column=custom_duration_column, sticky="e")

        ttk.Button(menu, text="Play", command=self._start_round, style="Play.TButton").pack(fill="x")
        ttk.Label(menu, textvariable=self._error, foreground="#a61b1b", wraplength=320).pack(
            fill="x", pady=(8, 0)
        )

        profile = ttk.Frame(layout, padding=16, borderwidth=1, relief="solid")
        profile.grid(row=1, column=2, sticky="nsew", padx=(16, 0))
        avatar = tk.Canvas(
            profile, width=76, height=76, borderwidth=0, highlightthickness=0,
            background=ttk.Style(self).lookup("TFrame", "background"),
        )
        avatar.create_oval(2, 2, 74, 74, outline="#707070", width=2)
        avatar.pack(pady=(0, 12))
        ttk.Label(profile, text="Streak  —").pack(anchor="w", pady=(0, 8))
        ttk.Label(profile, text="XP").pack(anchor="w")
        ttk.Progressbar(profile, mode="determinate", value=0).pack(fill="x", pady=(4, 12))
        ttk.Separator(profile).pack(fill="x", pady=(0, 12))

        ttk.Label(profile, text="High scores").pack(anchor="w", pady=(0, 4))
        high_scores = ttk.Frame(profile)
        high_scores.pack(fill="x")
        high_scores.columnconfigure(0, weight=1)
        for row, label in enumerate(DIFFICULTY_LABELS.values()):
            ttk.Label(high_scores, text=label).grid(row=row, column=0, sticky="w", pady=2)
            ttk.Label(high_scores, text="—").grid(row=row, column=1, sticky="e")

        self._show_settings()
        self.update_idletasks()
        duration.columnconfigure(custom_duration_column, minsize=self._duration_input.winfo_reqwidth())
        duration.rowconfigure(0, minsize=self._duration_input.winfo_reqheight())
        self._refresh_duration_input()

    def _clear_error(self) -> None:
        self._error.set("")

    def _show_settings(self) -> None:
        self._settings.pack(fill="both", expand=True)

    def _refresh_duration_input(self) -> None:
        if self._duration.get() == CUSTOM_DURATION:
            self._duration_input.grid()
            self._duration_entry.focus_set()
        else:
            self._duration_input.grid_remove()
        self._clear_error()

    def _edit_custom(self) -> None:
        self._difficulty.set(CUSTOM_DIFFICULTY)
        self._clear_error()
        dialog = _CustomDialog(self.winfo_toplevel(), self._custom_operations, self._custom_ranges)
        if dialog.result is not None:
            self._custom_operations, self._custom_ranges = dialog.result

    def _start_round(self) -> None:
        seconds = self._duration.get()
        if seconds == CUSTOM_DURATION:
            try:
                seconds = int(self._custom_duration.get())
            except ValueError:
                self._error.set("Enter a positive whole number of seconds.")
                self._duration_entry.focus_set()
                return

        level = self._difficulty.get()
        if level == CUSTOM_DIFFICULTY:
            operations, difficulty = self._custom_operations, self._custom_ranges
        else:
            operations, difficulty = CLASSIC_OPERATIONS, Difficulty(level)
        try:
            game_round = GameRound(operations, difficulty, seconds)
        except ValueError as error:
            self._error.set(f"{str(error).capitalize()}.")
            return

        self._clear_error()
        self._settings.pack_forget()
        view = _RoundView(self, game_round, self._show_settings)
        view.pack(fill="both", expand=True)
        view.focus_answer()


class _PresetInfoButton(ttk.Button):
    def __init__(self, parent: tk.Misc, difficulty: Difficulty) -> None:
        super().__init__(parent, text="ⓘ", width=3, command=self._show_info, style="MenuIcon.TButton")
        self._difficulty = difficulty
        self._tooltip: tk.Toplevel | None = None
        self.bind("<Enter>", self._show_info)
        self.bind("<FocusIn>", self._show_info)
        self.bind("<Leave>", self._hide_info)
        self.bind("<FocusOut>", self._hide_info)
        self.bind("<Unmap>", self._hide_info)

    def _show_info(self, _event: tk.Event | None = None) -> None:
        if self._tooltip is not None:
            return

        tooltip = tk.Toplevel(self)
        self._tooltip = tooltip
        tooltip.withdraw()
        tooltip.overrideredirect(True)
        tooltip.transient(self.winfo_toplevel())
        content = ttk.Frame(tooltip, padding=(12, 8), borderwidth=1, relief="solid")
        content.pack()

        ranges = LIMITS[self._difficulty]
        for operation in CLASSIC_OPERATIONS:
            fields = []
            for name, label in RANGE_FIELDS[operation]:
                bounds = getattr(ranges, name)
                fields.append(f"{label.lower()} {bounds.minimum} to {bounds.maximum}")
            ttk.Label(content, text=f"{OPERATION_LABELS[operation]}  ·  {', '.join(fields)}").pack(
                anchor="w", pady=2
            )

        tooltip.update_idletasks()
        width, height = tooltip.winfo_reqwidth(), tooltip.winfo_reqheight()
        x = self.winfo_rootx() + self.winfo_width() + 8
        if x + width > self.winfo_screenwidth():
            x = max(0, self.winfo_rootx() - width - 8)
        y = max(0, min(self.winfo_rooty(), self.winfo_screenheight() - height))
        tooltip.geometry(f"+{x}+{y}")
        tooltip.deiconify()

    def _hide_info(self, _event: tk.Event | None = None) -> None:
        if self._tooltip is not None:
            self._tooltip.destroy()
            self._tooltip = None


class _CustomDialog(simpledialog.Dialog):
    def __init__(self, parent: tk.Misc, operations: tuple[Operation, ...], ranges: ProblemRanges) -> None:
        self._operations = operations
        self._ranges = ranges
        super().__init__(parent, title="Custom difficulty")

    def body(self, master: tk.Frame) -> ttk.Checkbutton:
        self._values: dict[str, tuple[tk.StringVar, ...]] = {}
        for fields in RANGE_FIELDS.values():
            for name, _ in fields:
                value = getattr(self._ranges, name)
                bounds = (value.minimum, value.maximum) if isinstance(value, IntRange) else (value,)
                self._values[name] = tuple(tk.StringVar(self, value=bound) for bound in bounds)

        panel = ttk.Frame(master, padding=(12, 8, 12, 0))
        panel.pack(fill="both", expand=True)

        operations = ttk.LabelFrame(panel, text="Operations", padding=(12, 8))
        operations.pack(fill="x", pady=(0, 12))
        operations.columnconfigure((0, 1), weight=1)
        self._selected = {
            operation: tk.BooleanVar(self, value=operation in self._operations)
            for operation in OPERATION_LABELS
        }
        for index, (operation, label) in enumerate(OPERATION_LABELS.items()):
            ttk.Checkbutton(operations, text=label, variable=self._selected[operation]).grid(
                row=index // 2, column=index % 2, sticky="w", padx=(0, 12), pady=2
            )
        self._first_operation = operations.winfo_children()[0]

        ttk.Label(panel, text="Ranges for").pack(anchor="w")
        self._operation = ttk.Combobox(panel, state="readonly", values=tuple(OPERATION_LABELS.values()))
        self._operation.current(0)
        self._operation.bind("<<ComboboxSelected>>", self._show_fields)
        self._operation.pack(fill="x", pady=(4, 12))

        self._fields = ttk.Frame(panel)
        self._fields.pack(fill="x")
        self._error = tk.StringVar(self)
        ttk.Label(panel, textvariable=self._error, foreground="#a61b1b", wraplength=320).pack(
            fill="x", pady=(8, 0)
        )
        self._show_fields()
        return self._first_operation

    def buttonbox(self) -> None:
        buttons = ttk.Frame(self, padding=(12, 0, 12, 12))
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Apply", command=self.ok).pack(side="right")
        ttk.Button(buttons, text="Cancel", command=self.cancel).pack(side="right", padx=(0, 8))
        self.bind("<Return>", self.ok)
        self.bind("<Escape>", self.cancel)

    def _show_fields(self, _event: tk.Event | None = None) -> None:
        for widget in self._fields.winfo_children():
            widget.destroy()
        self._error.set("")
        self._first_entry: dict[str, ttk.Entry] = {}

        operation = tuple(OPERATION_LABELS)[self._operation.current()]
        if operation is not Operation.SQUARE:
            ttk.Label(self._fields, text="Minimum").grid(row=0, column=1, sticky="w", padx=4)
        ttk.Label(self._fields, text="Maximum").grid(row=0, column=2, sticky="w", padx=4)
        for row, (name, label) in enumerate(RANGE_FIELDS[operation], start=1):
            ttk.Label(self._fields, text=label, width=20).grid(row=row, column=0, sticky="w")
            inputs = self._values[name]
            for index, value in enumerate(inputs):
                entry = ttk.Entry(self._fields, textvariable=value, width=10)
                entry.grid(row=row, column=3 - len(inputs) + index, padx=4, pady=3)
                if index == 0:
                    self._first_entry[name] = entry

    def _show_error(self, operation: Operation, name: str, message: str) -> bool:
        self._operation.current(tuple(OPERATION_LABELS).index(operation))
        self._show_fields()
        self.initial_focus = self._first_entry[name]
        self._error.set(message)
        return False

    def validate(self) -> bool:
        operations = tuple(operation for operation, selected in self._selected.items() if selected.get())
        if not operations:
            self.initial_focus = self._first_operation
            self._error.set("Choose at least one operation.")
            return False

        updates: dict[str, IntRange | int] = {}
        for operation, fields in RANGE_FIELDS.items():
            for name, label in fields:
                try:
                    bounds = tuple(int(value.get()) for value in self._values[name])
                except ValueError:
                    return self._show_error(operation, name, f"Enter whole numbers for {label.lower()}.")

                try:
                    updates[name] = IntRange(*bounds) if len(bounds) == 2 else bounds[0]
                except ValueError:
                    return self._show_error(operation, name, f"The minimum exceeds the maximum for {label.lower()}.")

        try:
            ranges = replace(self._ranges, **updates)
        except ValueError as error:
            details = RANGE_MODEL_ERRORS.get(str(error))
            if details is not None:
                return self._show_error(*details)
            self.initial_focus = self._operation
            self._error.set("Check the ranges and try again.")
            return False
        self.result = operations, ranges
        return True


class _RoundView(ttk.Frame):
    def __init__(
        self, parent: QuickMath, game_round: GameRound, return_to_settings: Callable[[], None]
    ) -> None:
        super().__init__(parent)
        self._round = game_round
        self._return_to_settings = return_to_settings
        self._answer = tk.StringVar(self)
        self._timer_job: str | None = None

        status = ttk.Frame(self)
        status.pack(fill="x")
        self._timer = ttk.Label(status)
        self._timer.pack(side="left")
        self._score = ttk.Label(status)
        self._score.pack(side="right")

        ttk.Button(self, text="Exit round", command=self._go_back).pack(side="bottom", pady=(12, 0))

        problem = ttk.Frame(self)
        problem.pack(expand=True)
        self._prompt = ttk.Label(problem, style="Problem.TLabel")
        self._prompt.pack(pady=(0, 16))
        ttk.Label(problem, text="Answer").pack(pady=(0, 4))
        self._entry = ttk.Entry(problem, textvariable=self._answer, justify="center", width=16)
        self._entry.pack()

        self._trace: str | None = self._answer.trace_add("write", self._answer_changed)
        self._show_problem()
        self._update_timer()

    def focus_answer(self) -> None:
        self._entry.focus_set()

    def _show_problem(self) -> None:
        problem = self._round.current_problem
        if problem is not None:
            self._prompt.configure(text=f"{problem.prompt} =")
        self._score.configure(text=f"Score  {self._round.score}")

    def _answer_changed(self, *_: str) -> None:
        if self._round.submit_answer(self._answer.get()):
            self._answer.set("")
            self._show_problem()

    def _update_timer(self) -> None:
        self._timer_job = None
        seconds = ceil(self._round.remaining_seconds)
        if seconds:
            self._timer.configure(text=f"Time  {seconds} s")
            self._timer_job = self.after(100, self._update_timer)
            return

        self._stop_updates()
        self._show_results()

    def _stop_updates(self) -> None:
        if self._timer_job is not None:
            self.after_cancel(self._timer_job)
            self._timer_job = None
        if self._trace is not None:
            self._answer.trace_remove("write", self._trace)
            self._trace = None

    def destroy(self) -> None:
        self._stop_updates()
        super().destroy()

    def _show_results(self) -> None:
        for widget in self.winfo_children():
            widget.destroy()

        ttk.Label(self, text="Round results", style="Heading.TLabel").pack(anchor="w")
        ttk.Label(self, text=f"Total score  {self._round.score}", style="Problem.TLabel").pack(
            anchor="w", pady=(8, 12)
        )

        scores = ttk.Frame(self)
        scores.pack(fill="x")
        scores.columnconfigure(0, weight=1)
        ttk.Label(scores, text="Operation").grid(row=0, column=0, sticky="w")
        ttk.Label(scores, text="Solved").grid(row=0, column=1, sticky="e", padx=(0, 24))
        ttk.Label(scores, text="Points").grid(row=0, column=2, sticky="e")
        ttk.Separator(scores).grid(row=1, column=0, columnspan=3, sticky="ew", pady=(3, 5))
        for row, (operation, solved) in enumerate(self._round.solved_by_operation.items(), start=2):
            ttk.Label(scores, text=OPERATION_LABELS[operation]).grid(row=row, column=0, sticky="w", pady=1)
            ttk.Label(scores, text=str(solved)).grid(row=row, column=1, sticky="e", padx=(0, 24), pady=1)
            ttk.Label(scores, text=str(solved)).grid(row=row, column=2, sticky="e", pady=1)

        back = ttk.Button(self, text="Back to settings", command=self._go_back)
        back.pack(side="bottom", anchor="e", pady=(12, 0))
        back.focus_set()

    def _go_back(self) -> None:
        self.destroy()
        self._return_to_settings()


def main() -> None:
    root = tk.Tk()
    root.title(APP_TITLE)
    style = ttk.Style(root)
    style.configure("Title.TLabel", font=("Segoe UI", 36, "bold"))
    style.configure("Heading.TLabel", font=("Segoe UI", 18, "bold"))
    style.configure("Problem.TLabel", font=("Segoe UI", 22, "bold"))
    style.configure("Difficulty.TRadiobutton", font=("Segoe UI", 13), padding=(6, 8))
    style.configure("MenuIcon.TButton", font=("Segoe UI Symbol", 13))
    style.configure("Play.TButton", font=("Segoe UI", 14, "bold"), padding=(12, 10))
    app = QuickMath(root)
    app.pack(fill="both", expand=True)
    root.update_idletasks()
    root.minsize(max(480, app.winfo_reqwidth()), app.winfo_reqheight())
    root.geometry("1040x640")
    root.bind("<Escape>", lambda _: root.attributes("-fullscreen", False))
    root.bind("<F11>", lambda _: root.attributes("-fullscreen", not root.attributes("-fullscreen")))
    root.mainloop()
