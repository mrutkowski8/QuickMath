from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum
from math import isqrt
from random import Random, randint
from time import monotonic


class Operation(StrEnum):
    ADDITION = "addition"
    SUBTRACTION = "subtraction"
    MULTIPLICATION = "multiplication"
    DIVISION = "division"
    SQUARE = "square"
    SQUARE_ROOT = "square_root"
    REMAINDER = "remainder"
    DELTA = "delta"


class Difficulty(StrEnum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


@dataclass(frozen=True)
class Problem:
    operation: Operation
    prompt: str
    answer: int


@dataclass(frozen=True)
class IntRange:
    minimum: int
    maximum: int

    def __post_init__(self) -> None:
        if type(self.minimum) is not int or type(self.maximum) is not int:
            raise ValueError("range bounds must be integers")
        if self.minimum > self.maximum:
            raise ValueError("range minimum must be at most its maximum")


@dataclass(frozen=True)
class ProblemRanges:
    addition_left: IntRange
    addition_right: IntRange
    subtraction_left: IntRange
    subtraction_right: IntRange
    multiplication_left: IntRange
    multiplication_right: IntRange
    division_divisor: IntRange
    division_quotient: IntRange
    square_max_result: int
    square_root_result: IntRange
    delta_a: IntRange
    delta_b: IntRange
    delta_c: IntRange
    remainder_dividend: IntRange = IntRange(1, 25)
    remainder_divisor: IntRange = IntRange(2, 5)

    def __post_init__(self) -> None:
        if self.division_divisor.minimum <= 0 <= self.division_divisor.maximum:
            raise ValueError("divisor range must exclude zero")
        if type(self.square_max_result) is not int or self.square_max_result < 1:
            raise ValueError("square result limit must be a positive integer")
        if self.square_root_result.minimum < 0:
            raise ValueError("square root result range must be nonnegative")
        if self.delta_a.minimum <= 0 <= self.delta_a.maximum:
            raise ValueError("delta coefficient a range must exclude zero")
        if self.remainder_dividend.minimum < 0:
            raise ValueError("remainder dividend must be nonnegative")
        if self.remainder_divisor.minimum < 1:
            raise ValueError("remainder divisor must be positive")


def _preset_ranges(
    addend: int, factor: int, square_base: int, delta_a: int, delta_bc: int
) -> ProblemRanges:
    addends = IntRange(1, addend)
    factors = IntRange(1, factor)
    delta_bc_range = IntRange(-delta_bc, delta_bc)
    return ProblemRanges(
        addition_left=addends,
        addition_right=addends,
        subtraction_left=addends,
        subtraction_right=addends,
        multiplication_left=factors,
        multiplication_right=factors,
        division_divisor=factors,
        division_quotient=factors,
        square_max_result=square_base**2,
        square_root_result=IntRange(1, square_base),
        delta_a=IntRange(1, delta_a),
        delta_b=delta_bc_range,
        delta_c=delta_bc_range,
        remainder_dividend=IntRange(1, factor**2),
        remainder_divisor=IntRange(2, factor),
    )


def _classic_preset(base: ProblemRanges, max_operand: int, max_factor: int) -> ProblemRanges:
    operands = IntRange(2, max_operand)
    factors = IntRange(2, max_factor)
    return replace(
        base,
        addition_left=operands,
        addition_right=operands,
        subtraction_left=operands,
        subtraction_right=operands,
        multiplication_left=factors,
        multiplication_right=operands,
        division_divisor=factors,
        division_quotient=operands,
    )


DEFAULT_CUSTOM_RANGES = _preset_ranges(addend=10, factor=5, square_base=10, delta_a=2, delta_bc=5)

LIMITS = {
    Difficulty.EASY: _classic_preset(DEFAULT_CUSTOM_RANGES, max_operand=20, max_factor=6),
    Difficulty.MEDIUM: _classic_preset(
        _preset_ranges(addend=50, factor=10, square_base=20, delta_a=5, delta_bc=10),
        max_operand=50,
        max_factor=8,
    ),
    Difficulty.HARD: _classic_preset(
        _preset_ranges(addend=100, factor=15, square_base=30, delta_a=10, delta_bc=20),
        max_operand=100,
        max_factor=12,
    ),
}

ROUND_DURATIONS = (30, 60, 120)


def _quadratic_equation(a: int, b: int, c: int) -> str:
    leading_sign = "−" if a < 0 else ""
    leading_magnitude = str(abs(a)) if abs(a) != 1 else ""
    terms = [f"{leading_sign}{leading_magnitude}x²"]
    for coefficient, variable in ((b, "x"), (c, "")):
        if coefficient:
            sign = "+" if coefficient > 0 else "−"
            magnitude = "" if variable and abs(coefficient) == 1 else str(abs(coefficient))
            terms.append(f"{sign} {magnitude}{variable}")
    return " ".join(terms) + " = 0"


def generate_problem(
    operation: Operation, difficulty: Difficulty | ProblemRanges, rng: Random | None = None
) -> Problem:
    ranges = difficulty if isinstance(difficulty, ProblemRanges) else LIMITS[difficulty]
    draw = rng.randint if rng is not None else randint

    def draw_range(bounds: IntRange) -> int:
        return draw(bounds.minimum, bounds.maximum)

    match operation:
        case Operation.ADDITION:
            left = draw_range(ranges.addition_left)
            right = draw_range(ranges.addition_right)
            return Problem(operation, f"{left} + {right}", left + right)
        case Operation.SUBTRACTION:
            left = draw_range(ranges.subtraction_left)
            right = draw_range(ranges.subtraction_right)
            return Problem(operation, f"{left} − {right}", left - right)
        case Operation.MULTIPLICATION:
            left = draw_range(ranges.multiplication_left)
            right = draw_range(ranges.multiplication_right)
            return Problem(operation, f"{left} × {right}", left * right)
        case Operation.DIVISION:
            divisor = draw_range(ranges.division_divisor)
            quotient = draw_range(ranges.division_quotient)
            return Problem(operation, f"{divisor * quotient} ÷ {divisor}", quotient)
        case Operation.SQUARE:
            base = draw(1, isqrt(ranges.square_max_result))
            return Problem(operation, f"{base}²", base**2)
        case Operation.SQUARE_ROOT:
            root = draw_range(ranges.square_root_result)
            return Problem(operation, f"√{root**2}", root)
        case Operation.REMAINDER:
            dividend = draw_range(ranges.remainder_dividend)
            divisor = draw_range(ranges.remainder_divisor)
            return Problem(operation, f"{dividend} mod {divisor}", dividend % divisor)
        case Operation.DELTA:
            a = draw_range(ranges.delta_a)
            b = draw_range(ranges.delta_b)
            c = draw_range(ranges.delta_c)
            return Problem(operation, f"Δ({_quadratic_equation(a, b, c)})", b**2 - 4 * a * c)

    raise ValueError("unknown operation")


class GameRound:
    def __init__(
        self,
        operations: Sequence[Operation],
        difficulty: Difficulty | ProblemRanges,
        duration_seconds: int,
        *,
        rng: Random | None = None,
        clock: Callable[[], float] = monotonic,
        start_immediately: bool = True,
    ) -> None:
        self._operations = tuple(dict.fromkeys(operations))
        if not self._operations:
            raise ValueError("select at least one operation")
        if type(duration_seconds) is not int or duration_seconds <= 0:
            raise ValueError("round duration must be a positive whole number of seconds")
        try:
            duration = float(duration_seconds)
        except OverflowError:
            raise ValueError("round duration is too large") from None

        self._difficulty = difficulty
        self._rng = rng if rng is not None else Random()
        self._clock = clock
        self._duration_seconds = duration_seconds
        self._duration = duration
        self._solved_by_operation = dict.fromkeys(self._operations, 0)
        self._current_problem = self._draw_problem()
        self._deadline: float | None = None
        if start_immediately:
            self.start()

    def start(self) -> None:
        if self._deadline is None:
            self._deadline = self._clock() + self._duration

    @property
    def duration_seconds(self) -> int:
        return self._duration_seconds

    @property
    def remaining_seconds(self) -> float:
        if self._deadline is None:
            return self._duration
        return max(0.0, self._deadline - self._clock())

    @property
    def is_over(self) -> bool:
        return self.remaining_seconds == 0

    @property
    def current_problem(self) -> Problem | None:
        return None if self.is_over else self._current_problem

    @property
    def solved_by_operation(self) -> dict[Operation, int]:
        return self._solved_by_operation.copy()

    @property
    def score(self) -> int:
        return sum(self._solved_by_operation.values())

    def submit_answer(self, answer: int | str) -> bool:
        if self._deadline is None or self.is_over:
            return False
        if isinstance(answer, str):
            try:
                answer = int(answer)
            except ValueError:
                return False
        if answer != self._current_problem.answer:
            return False

        operation = self._current_problem.operation
        self._current_problem = self._draw_problem()
        self._solved_by_operation[operation] += 1
        return True

    def _draw_problem(self) -> Problem:
        operation = self._rng.choice(self._operations)
        return generate_problem(operation, self._difficulty, self._rng)
