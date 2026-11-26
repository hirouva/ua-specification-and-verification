"""One-step symbolic image against explicit guarded-command successors.

Expected successors come from the explicit model, which is the independent
reference. This file does not reimplement that stepping.
"""

from itertools import product

from bdd_smc.expressions import And, Const, Not, Var
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.symbolic import compile_model, symbolic_post


def _safe_mutex() -> Model:
    p = Var("p")
    q = Var("q")
    return Model(
        name="mutex-safe",
        variables=("p", "q"),
        initial=And(Not(p), Not(q)),
        bad=And(p, q),
        commands=(
            GuardedCommand(name="enter_p", guard=And(Not(p), Not(q)), updates={"p": Const(True)}),
            GuardedCommand(name="exit_p", guard=And(p, Not(q)), updates={"p": Const(False)}),
            GuardedCommand(name="enter_q", guard=And(Not(p), Not(q)), updates={"q": Const(True)}),
            GuardedCommand(name="exit_q", guard=And(Not(p), q), updates={"q": Const(False)}),
        ),
    )


def _satisfies(bdd, variables, bits) -> bool:
    point = bdd
    for variable, bit in zip(variables, bits, strict=True):
        point = point & (variable if bit else ~variable)
    return point.satisfiable()


def test_variable_order_is_interleaved_and_mapped_by_number() -> None:
    compiled = compile_model(_safe_mutex())

    assert compiled.current_numbers == (0, 2)
    assert compiled.next_numbers == (1, 3)


def test_transition_matches_explicit_successors_on_every_pair() -> None:
    model = _safe_mutex()
    compiled = compile_model(model)
    for source in product((0, 1), repeat=2):
        expected = set(model.successors(source))
        for target in product((0, 1), repeat=2):
            point = compiled.manager.true()
            for variable, bit in zip(compiled.current, source, strict=True):
                point = point & (variable if bit else ~variable)
            for variable, bit in zip(compiled.nxt, target, strict=True):
                point = point & (variable if bit else ~variable)
            assert (compiled.transition & point).satisfiable() == (target in expected)


def test_symbolic_post_of_one_state_matches_explicit_successors() -> None:
    model = _safe_mutex()
    compiled = compile_model(model)
    source = (0, 0)
    reachable = compiled.manager.true()
    for variable, bit in zip(compiled.current, source, strict=True):
        reachable = reachable & (variable if bit else ~variable)

    image = symbolic_post(compiled, reachable)
    expected = set(model.successors(source))

    for target in product((0, 1), repeat=2):
        assert _satisfies(image, compiled.current, target) == (target in expected)


def test_swap_is_simultaneous_in_the_transition_relation() -> None:
    model = Model(
        name="swap",
        variables=("p", "q"),
        initial=And(Var("p"), Not(Var("q"))),
        bad=Const(False),
        commands=(
            GuardedCommand(
                name="swap",
                guard=Const(True),
                updates={"p": Var("q"), "q": Var("p")},
            ),
        ),
    )
    compiled = compile_model(model)
    source = (1, 0)
    reachable = compiled.current[0] & ~compiled.current[1]
    image = symbolic_post(compiled, reachable)

    assert model.successors(source) == ((0, 1),)
    assert _satisfies(image, compiled.current, (0, 1))
    assert not _satisfies(image, compiled.current, (1, 0))


def test_empty_command_list_stutters() -> None:
    model = Model(
        name="idle",
        variables=("p",),
        initial=Not(Var("p")),
        bad=Const(False),
        commands=(),
    )
    compiled = compile_model(model)
    source = (0,)
    reachable = ~compiled.current[0]
    image = symbolic_post(compiled, reachable)

    assert _satisfies(image, compiled.current, (0,))
    assert not _satisfies(image, compiled.current, (1,))
    assert model.successors(source) == ((0,),)
