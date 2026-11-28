"""Generated product command names are indexes, not plant command strings."""

from bdd_smc.explicit import check
from bdd_smc.expressions import Const, Var
from bdd_smc.model import GuardedCommand, Model
from bdd_smc.monitor import FiniteMonitor
from bdd_smc.monitor_product import build_monitored_product

_EXPECTED_NAMES = (
    "c0__q0__0",
    "c0__q0__1",
    "c1__q0__0",
    "c1__q0__1",
    "c2__q0__0",
    "c2__q0__1",
)


def test_plant_commands_named_stutter_and_c0_build_index_named_product() -> None:
    plant = Model(
        name="colliding",
        variables=("flag",),
        initial=Const(True),
        bad=Const(False),
        commands=(
            GuardedCommand("stutter", Var("flag"), {"flag": Const(False)}),
            GuardedCommand("c0", Const(True), {"flag": Const(True)}),
        ),
    )
    monitor = FiniteMonitor(
        name="hold",
        states=("ok",),
        initial_state="ok",
        observations=(("flag", Var("flag")),),
        transitions=((("ok", (0,)), "ok"), (("ok", (1,)), "ok")),
        bad_states=frozenset(),
        plant_variables=("flag",),
    )

    product = build_monitored_product(plant, monitor)
    names = tuple(command.name for command in product.model.commands)

    assert names == _EXPECTED_NAMES
    assert len(names) == len(set(names))
    for name in names:
        assert name not in {"stutter", "c0"}
        assert not name.startswith("stutter__")
    assert names[2].startswith("c1__")
    verdict = check(product.model)
    assert verdict.result == "PASS"
