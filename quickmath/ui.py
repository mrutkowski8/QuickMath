import tkinter as tk
from collections.abc import Callable
from math import ceil
from tkinter import ttk

from .game import ROUND_DURATIONS, Difficulty, GameRound, Operation


OPERATION_LABELS = {
    Operation.ADDITION: "Dodawanie",
    Operation.SUBTRACTION: "Odejmowanie",
    Operation.MULTIPLICATION: "Mnożenie",
    Operation.DIVISION: "Dzielenie",
    Operation.SQUARE: "Podnoszenie do kwadratu",
    Operation.SQUARE_ROOT: "Pierwiastek kwadratowy",
    Operation.DELTA: "Delta",
}
DIFFICULTY_LABELS = {
    Difficulty.EASY: "Łatwy",
    Difficulty.MEDIUM: "Średni",
    Difficulty.HARD: "Trudny",
}
DEFAULT_OPERATIONS = (
    Operation.ADDITION,
    Operation.SUBTRACTION,
    Operation.MULTIPLICATION,
    Operation.DIVISION,
)


class QuickMath(ttk.Frame):
    def __init__(self, parent: tk.Tk) -> None:
        super().__init__(parent, padding=24)
        self._selected = {
            operation: tk.BooleanVar(self, value=operation in DEFAULT_OPERATIONS)
            for operation in Operation
        }
        self._difficulty = tk.StringVar(self, value=Difficulty.EASY)
        self._duration = tk.IntVar(self, value=60)
        self._error = tk.StringVar(self)

        self._settings = ttk.Frame(self)
        ttk.Label(self._settings, text="Ustawienia rundy", style="Heading.TLabel").pack(anchor="w")

        operations = ttk.LabelFrame(self._settings, text="Działania", padding=(12, 8))
        operations.pack(fill="x", pady=(16, 8))
        operations.columnconfigure((0, 1), weight=1)
        for index, (operation, label) in enumerate(OPERATION_LABELS.items()):
            ttk.Checkbutton(
                operations, text=label, variable=self._selected[operation], command=self._clear_error
            ).grid(row=index // 2, column=index % 2, sticky="w", padx=(0, 12), pady=2)

        difficulty = ttk.LabelFrame(self._settings, text="Poziom trudności", padding=(12, 8))
        difficulty.pack(fill="x", pady=(0, 8))
        for level, label in DIFFICULTY_LABELS.items():
            ttk.Radiobutton(difficulty, text=label, variable=self._difficulty, value=level).pack(
                side="left", padx=(0, 16)
            )

        duration = ttk.LabelFrame(self._settings, text="Czas rundy", padding=(12, 8))
        duration.pack(fill="x", pady=(0, 12))
        for seconds in ROUND_DURATIONS:
            ttk.Radiobutton(duration, text=f"{seconds} s", variable=self._duration, value=seconds).pack(
                side="left", padx=(0, 16)
            )

        actions = ttk.Frame(self._settings)
        actions.pack(fill="x", pady=(4, 0))
        ttk.Button(actions, text="Rozpocznij rundę", command=self._start_round).pack(side="right")
        ttk.Label(actions, textvariable=self._error, foreground="#a61b1b").pack(side="left")
        self._show_settings()

    def _clear_error(self) -> None:
        self._error.set("")

    def _show_settings(self) -> None:
        self._settings.pack(fill="both", expand=True)

    def _start_round(self) -> None:
        operations = [operation for operation, selected in self._selected.items() if selected.get()]
        if not operations:
            self._error.set("Wybierz co najmniej jedno działanie.")
            return

        self._settings.pack_forget()
        game_round = GameRound(operations, Difficulty(self._difficulty.get()), self._duration.get())
        view = _RoundView(self, game_round, self._show_settings)
        view.pack(fill="both", expand=True)
        view.focus_answer()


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
        ttk.Label(problem, text="Odpowiedź").pack(pady=(0, 4))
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
        self._score.configure(text=f"Wynik  {self._round.score}")

    def _answer_changed(self, *_: str) -> None:
        if self._round.submit_answer(self._answer.get()):
            self._answer.set("")
            self._show_problem()

    def _update_timer(self) -> None:
        seconds = ceil(self._round.remaining_seconds)
        self._timer.configure(text=f"Czas  {seconds} s")
        if seconds:
            self.after(100, self._update_timer)
            return

        self._answer.trace_remove("write", self._trace)
        self._entry.state(["disabled"])
        self._prompt.configure(text="Koniec rundy")
        back = ttk.Button(self, text="Wróć do ustawień", command=self._go_back)
        back.pack(pady=12)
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
