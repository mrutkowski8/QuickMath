from dataclasses import dataclass
from enum import StrEnum
from random import Random, randint


class Operation(StrEnum):
    ADDITION = "addition"
    SUBTRACTION = "subtraction"
    MULTIPLICATION = "multiplication"
    DIVISION = "division"
    SQUARE = "square"
    SQUARE_ROOT = "square_root"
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
class Limits:
    addend: int
    factor: int
    square_base: int
    delta_a: int
    delta_bc: int


LIMITS = {
    Difficulty.EASY: Limits(addend=10, factor=5, square_base=10, delta_a=2, delta_bc=5),
    Difficulty.MEDIUM: Limits(addend=50, factor=10, square_base=20, delta_a=5, delta_bc=10),
    Difficulty.HARD: Limits(addend=100, factor=15, square_base=30, delta_a=10, delta_bc=20),
}


def generate_problem(
    operation: Operation, difficulty: Difficulty, rng: Random | None = None
) -> Problem:
    limits = LIMITS[difficulty]
    draw = rng.randint if rng is not None else randint

    match operation:
        case Operation.ADDITION:
            left = draw(1, limits.addend)
            right = draw(1, limits.addend)
            return Problem(operation, f"{left} + {right}", left + right)
        case Operation.SUBTRACTION:
            left = draw(1, limits.addend)
            right = draw(1, limits.addend)
            return Problem(operation, f"{left} − {right}", left - right)
        case Operation.MULTIPLICATION:
            left = draw(1, limits.factor)
            right = draw(1, limits.factor)
            return Problem(operation, f"{left} × {right}", left * right)
        case Operation.DIVISION:
            divisor = draw(1, limits.factor)
            quotient = draw(1, limits.factor)
            return Problem(operation, f"{divisor * quotient} ÷ {divisor}", quotient)
        case Operation.SQUARE:
            base = draw(1, limits.square_base)
            return Problem(operation, f"{base}²", base**2)
        case Operation.SQUARE_ROOT:
            root = draw(1, limits.square_base)
            return Problem(operation, f"√{root**2}", root)
        case Operation.DELTA:
            a = draw(1, limits.delta_a)
            b = draw(-limits.delta_bc, limits.delta_bc)
            c = draw(-limits.delta_bc, limits.delta_bc)
            return Problem(operation, f"Δ (a = {a}, b = {b}, c = {c})", b**2 - 4 * a * c)

    raise ValueError("unknown operation")
