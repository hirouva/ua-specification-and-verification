"""Explicit guarded-command model: validation and successors.

Expected successors are literals. This module does not import OxiDD.
"""

import ast
from pathlib import Path

import pytest

from bdd_smc.expressions import And, Const, Not, Or, Var, Xor
from bdd_smc.model import GuardedCommand, Model, ModelError


def test_constant_rejects_text_that_looks_like_a_truth_value() -> None:
    with pytest.raises(TypeError):
        Const("true")


def test_one_command_swaps_two_variables_using_the_old_state() -> None:
    model = Model(
        name="swap",
        variables=("p", "q"),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="swap",
                guard=Const(True),
                updates={"p": Var("q"), "q": Var("p")},
            ),
        ),
    )

    successors = model.successors((1, 0))

    assert successors == ((0, 1),)
    assert all(type(bit) is int for state in successors for bit in state)


def test_variable_omitted_from_the_update_keeps_its_value() -> None:
    model = Model(
        name="frame",
        variables=("p", "q"),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="clear-p",
                guard=Const(True),
                updates={"p": Const(False)},
            ),
        ),
    )

    assert model.successors((1, 1)) == ((0, 1),)


def test_two_enabled_commands_offer_two_successors() -> None:
    model = Model(
        name="choice",
        variables=("p",),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(name="set", guard=Const(True), updates={"p": Const(True)}),
            GuardedCommand(name="clear", guard=Const(True), updates={"p": Const(False)}),
        ),
    )

    assert model.successors((0,)) == ((1,), (0,))


def test_state_with_no_enabled_command_stutters_to_itself() -> None:
    model = Model(
        name="stuck",
        variables=("p", "q"),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="go",
                guard=Const(False),
                updates={"p": Const(True), "q": Const(True)},
            ),
        ),
    )

    assert model.successors((0, 1)) == ((0, 1),)


def test_empty_command_list_has_only_the_state_itself_as_successor() -> None:
    model = Model(
        name="idle",
        variables=("p",),
        initial=Const(True),
        bad=Const(False),
        commands=(),
    )

    assert model.successors((1,)) == ((1,),)


def test_negation_enables_a_command_only_when_the_variable_is_false() -> None:
    model = Model(
        name="neg",
        variables=("p",),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="rise",
                guard=Not(Var("p")),
                updates={"p": Const(True)},
            ),
        ),
    )

    assert model.successors((0,)) == ((1,),)
    assert model.successors((1,)) == ((1,),)


def test_conjunction_enables_a_command_only_when_both_variables_are_true() -> None:
    model = Model(
        name="both",
        variables=("p", "q"),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="leave",
                guard=And(Var("p"), Var("q")),
                updates={"p": Const(False)},
            ),
        ),
    )

    assert model.successors((1, 1)) == ((0, 1),)
    assert model.successors((1, 0)) == ((1, 0),)


def test_disjunction_enables_a_command_when_either_variable_is_true() -> None:
    model = Model(
        name="either",
        variables=("p", "q"),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="clear-q",
                guard=Or(Var("p"), Var("q")),
                updates={"q": Const(False)},
            ),
        ),
    )

    assert model.successors((0, 1)) == ((0, 0),)
    assert model.successors((0, 0)) == ((0, 0),)


def test_exclusive_or_writes_one_only_when_the_old_bits_differ() -> None:
    model = Model(
        name="xor",
        variables=("p", "q"),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="fold",
                guard=Const(True),
                updates={"p": Xor(Var("p"), Var("q"))},
            ),
        ),
    )

    assert model.successors((1, 1)) == ((0, 1),)
    assert model.successors((0, 1)) == ((1, 1),)


def test_duplicate_variable_names_are_rejected_when_the_model_is_built() -> None:
    with pytest.raises(ModelError, match="p"):
        Model(
            name="dup-vars",
            variables=("p", "q", "p"),
            initial=Const(True),
            bad=Const(False),
            commands=(),
        )


def test_duplicate_command_names_are_rejected_when_the_model_is_built() -> None:
    with pytest.raises(ModelError, match="enter"):
        Model(
            name="dup-cmds",
            variables=("p",),
            initial=Const(True),
            bad=Const(False),
            commands=(
                GuardedCommand(name="enter", guard=Const(True), updates={"p": Const(True)}),
                GuardedCommand(name="enter", guard=Const(False), updates={"p": Const(False)}),
            ),
        )


def test_unknown_variable_references_are_rejected_when_the_model_is_built() -> None:
    def build(
        initial: Const | Var | Not = Const(True),
        bad: Const | Var | Not = Const(False),
        guard: Const | Var | Not = Const(True),
        updates: dict[str, Const | Var | Not] | None = None,
    ) -> Model:
        return Model(
            name="unknown",
            variables=("p",),
            initial=initial,
            bad=bad,
            commands=(
                GuardedCommand(
                    name="step",
                    guard=guard,
                    updates={"p": Const(True)} if updates is None else updates,
                ),
            ),
        )

    with pytest.raises(ModelError, match="missing"):
        build(initial=Var("missing"))
    with pytest.raises(ModelError, match="missing"):
        build(bad=Not(Var("missing")))
    with pytest.raises(ModelError, match="missing"):
        build(guard=Var("missing"))
    with pytest.raises(ModelError, match="missing"):
        build(updates={"p": Var("missing")})


def test_update_of_an_unknown_variable_is_rejected_when_the_model_is_built() -> None:
    with pytest.raises(ModelError, match="ghost"):
        Model(
            name="bad-target",
            variables=("p",),
            initial=Const(True),
            bad=Const(False),
            commands=(
                GuardedCommand(
                    name="step",
                    guard=Const(True),
                    updates={"ghost": Const(True)},
                ),
            ),
        )


def test_successor_component_i_is_the_variable_at_that_index() -> None:
    model = Model(
        name="order",
        variables=("p", "q", "r"),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="set-q",
                guard=Const(True),
                updates={"q": Const(True)},
            ),
        ),
    )

    assert model.successors((1, 0, 1)) == ((1, 1, 1),)


def test_expression_and_model_modules_do_not_execute_strings_or_import_oxidd() -> None:
    package = Path(__file__).parents[1] / "src" / "bdd_smc"
    for filename in ("expressions.py", "model.py"):
        tree = ast.parse((package / filename).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported = [alias.name.split(".")[0] for alias in node.names]
                assert "oxidd" not in imported
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                assert root != "oxidd"
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                assert node.func.id not in {"eval", "exec"}
