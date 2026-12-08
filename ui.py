import tkinter as tk
from collections.abc import Callable
from dataclasses import replace
from math import ceil
from tkinter import simpledialog, ttk

from game import LIMITS, ROUND_DURATIONS, Difficulty, GameRound, IntRange, Operation, ProblemRanges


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
DEFAULT_OPERATIONS = (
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
        self._selected = {
            operation: tk.BooleanVar(self, value=operation in DEFAULT_OPERATIONS)
            for operation in Operation
        }
        self._difficulty = tk.StringVar(self, value=Difficulty.EASY)
        self._custom_ranges = LIMITS[Difficulty.EASY]
        self._duration = tk.IntVar(self, value=60)
        self._custom_duration = tk.StringVar(self, value="90")
        self._error = tk.StringVar(self)

        self._settings = ttk.Frame(self)
        ttk.Label(self._settings, text="Round settings", style="Heading.TLabel").pack(anchor="w")

        operations = ttk.LabelFrame(self._settings, text="Operations", padding=(12, 8))
        operations.pack(fill="x", pady=(16, 8))
        operations.columnconfigure((0, 1), weight=1, uniform="operations")
        for index, (operation, label) in enumerate(OPERATION_LABELS.items()):
            ttk.Checkbutton(
                operations, text=label, variable=self._selected[operation], command=self._clear_error
            ).grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 12), pady=2)

        difficulty = ttk.LabelFrame(self._settings, text="Difficulty", padding=(12, 8))
        difficulty.pack(fill="x", pady=(0, 8))
        choices = {**DIFFICULTY_LABELS, CUSTOM_DIFFICULTY: "Custom"}
        for column, (level, label) in enumerate(choices.items()):
            ttk.Radiobutton(
                difficulty, text=label, variable=self._difficulty, value=level,
                command=self._refresh_custom_controls,
            ).grid(row=0, column=column, sticky="w", padx=(0, 12))
        self._ranges_button = ttk.Button(
            difficulty, text="Edit ranges…", command=self._edit_ranges
        )
        self._ranges_button.grid(row=0, column=4, sticky="e")

        duration = ttk.LabelFrame(self._settings, text="Round duration", padding=(12, 8))
        duration.pack(fill="x", pady=(0, 12))
        durations = {seconds: f"{seconds} s" for seconds in ROUND_DURATIONS}
        durations[CUSTOM_DURATION] = "Custom"
        for column, (seconds, label) in enumerate(durations.items()):
            ttk.Radiobutton(
                duration, text=label, variable=self._duration, value=seconds,
                command=self._refresh_custom_controls,
            ).grid(row=0, column=column, sticky="w", padx=(0, 12))
        self._duration_input = ttk.Frame(duration)
        self._duration_entry = ttk.Entry(
            self._duration_input, textvariable=self._custom_duration, width=8, justify="right"
        )
        self._duration_entry.pack(side="left")
        ttk.Label(self._duration_input, text="s").pack(side="left", padx=(4, 0))
        self._duration_input.grid(row=0, column=4, sticky="e")

        actions = ttk.Frame(self._settings)
        actions.pack(fill="x", pady=(4, 0))
        ttk.Button(actions, text="Start round", command=self._start_round).pack(side="right")
        ttk.Label(actions, textvariable=self._error, foreground="#a61b1b").pack(side="left")
        self.update_idletasks()
        option_width = max(
            widget.winfo_reqwidth()
            for group in (difficulty, duration)
            for widget in group.winfo_children()
            if isinstance(widget, ttk.Radiobutton)
        )
        control_height = max(self._ranges_button.winfo_reqheight(), self._duration_input.winfo_reqheight())
        for group, control in ((difficulty, self._ranges_button), (duration, self._duration_input)):
            group.columnconfigure((0, 1, 2, 3), minsize=option_width + 12)
            group.columnconfigure(4, weight=1, minsize=control.winfo_reqwidth())
            group.rowconfigure(0, minsize=control_height)
        self._refresh_custom_controls()
        self._show_settings()

    def _clear_error(self) -> None:
        self._error.set("")

    def _show_settings(self) -> None:
        self._settings.pack(fill="both", expand=True)

    def _refresh_custom_controls(self) -> None:
        controls = (
            (self._ranges_button, self._difficulty.get() == CUSTOM_DIFFICULTY),
            (self._duration_input, self._duration.get() == CUSTOM_DURATION),
        )
        for control, visible in controls:
            if visible:
                control.grid()
            else:
                control.grid_remove()
        self._clear_error()

    def _edit_ranges(self) -> None:
        dialog = _RangesDialog(self.winfo_toplevel(), self._custom_ranges)
        if dialog.result is not None:
            self._custom_ranges = dialog.result

    def _start_round(self) -> None:
        operations = [operation for operation, selected in self._selected.items() if selected.get()]
        if not operations:
            self._error.set("Choose at least one operation.")
            return

        seconds = self._duration.get()
        if seconds == CUSTOM_DURATION:
            try:
                seconds = int(self._custom_duration.get())
            except ValueError:
                self._error.set("Enter a positive whole number of seconds.")
                self._duration_entry.focus_set()
                return

        level = self._difficulty.get()
        difficulty = self._custom_ranges if level == CUSTOM_DIFFICULTY else Difficulty(level)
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


class _RangesDialog(simpledialog.Dialog):
    def __init__(self, parent: tk.Misc, ranges: ProblemRanges) -> None:
        self._ranges = ranges
        super().__init__(parent, title="Custom ranges")

    def body(self, master: tk.Frame) -> ttk.Combobox:
        self._values: dict[str, tuple[tk.StringVar, ...]] = {}
        for fields in RANGE_FIELDS.values():
            for name, _ in fields:
                value = getattr(self._ranges, name)
                bounds = (value.minimum, value.maximum) if isinstance(value, IntRange) else (value,)
                self._values[name] = tuple(tk.StringVar(self, value=bound) for bound in bounds)

        panel = ttk.Frame(master, padding=(12, 8, 12, 0))
        panel.pack(fill="both", expand=True)
        ttk.Label(panel, text="Operation").pack(anchor="w")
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
        return self._operation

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
            self.result = replace(self._ranges, **updates)
        except ValueError as error:
            details = RANGE_MODEL_ERRORS.get(str(error))
            if details is not None:
                return self._show_error(*details)
            self.initial_focus = self._operation
            self._error.set("Check the ranges and try again.")
            return False
        return True


class _RoundView(ttk.Frame):
    def __init__(
        self, parent: QuickMath, game_round: GameRound, return_to_settings: Callable[[], None]
    ) -> None:
        super().__init__(parent)
        self._round = game_round
        self._return_to_settings = return_to_settings
        self._answer = tk.StringVar(self)

        status = ttk.Frame(self)
        status.pack(fill="x")
        self._timer = ttk.Label(status)
        self._timer.pack(side="left")
        self._score = ttk.Label(status)
        self._score.pack(side="right")

        problem = ttk.Frame(self)
        problem.pack(expand=True)
        self._prompt = ttk.Label(problem, style="Problem.TLabel")
        self._prompt.pack(pady=(0, 16))
        ttk.Label(problem, text="Answer").pack(pady=(0, 4))
        self._entry = ttk.Entry(problem, textvariable=self._answer, justify="center", width=16)
        self._entry.pack()

        self._trace = self._answer.trace_add("write", self._answer_changed)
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
        seconds = ceil(self._round.remaining_seconds)
        if seconds:
            self._timer.configure(text=f"Time  {seconds} s")
            self.after(100, self._update_timer)
            return

        self._answer.trace_remove("write", self._trace)
        self._show_results()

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
    root.title("QuickMath")
    style = ttk.Style(root)
    style.configure("Heading.TLabel", font=("Segoe UI", 18, "bold"))
    style.configure("Problem.TLabel", font=("Segoe UI", 22, "bold"))
    app = QuickMath(root)
    app.pack(fill="both", expand=True)
    root.update_idletasks()
    root.minsize(max(480, app.winfo_reqwidth()), app.winfo_reqheight())
    root.mainloop()
