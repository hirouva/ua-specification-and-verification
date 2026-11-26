"""Boolean expression trees. Values are data; nothing here is executed as code."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Const:
    value: bool

    def __post_init__(self) -> None:
        if type(self.value) is not bool:
            raise TypeError("a constant must be a Boolean, not text or another type")


@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Not:
    expr: "Expr"


@dataclass(frozen=True)
class And:
    lhs: "Expr"
    rhs: "Expr"


@dataclass(frozen=True)
class Or:
    lhs: "Expr"
    rhs: "Expr"


@dataclass(frozen=True)
class Xor:
    lhs: "Expr"
    rhs: "Expr"


Expr = Const | Var | Not | And | Or | Xor


def variable_names(expr: Expr) -> frozenset[str]:
    if isinstance(expr, Const):
        return frozenset()
    if isinstance(expr, Var):
        return frozenset((expr.name,))
    if isinstance(expr, Not):
        return variable_names(expr.expr)
    return variable_names(expr.lhs) | variable_names(expr.rhs)


def evaluate(expr: Expr, environment: dict[str, int]) -> int:
    if isinstance(expr, Const):
        return 1 if expr.value else 0
    if isinstance(expr, Var):
        return environment[expr.name]
    if isinstance(expr, Not):
        return 1 - evaluate(expr.expr, environment)
    if isinstance(expr, And):
        return evaluate(expr.lhs, environment) & evaluate(expr.rhs, environment)
    if isinstance(expr, Or):
        return evaluate(expr.lhs, environment) | evaluate(expr.rhs, environment)
    return evaluate(expr.lhs, environment) ^ evaluate(expr.rhs, environment)
