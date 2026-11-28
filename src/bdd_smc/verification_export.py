"""Export safety verdicts and validated symbolic counterexamples.

The public seam is ``export_safety_results``. It runs the supplied checkers
on a fixed catalog and writes the CSV, JSON, and Markdown report.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from bdd_smc.auth_history import (
    auth_history_safe,
    auth_history_unsafe,
    pin_history_monitor,
)
from bdd_smc.cross_check import CrossCheckError, compare
from bdd_smc.explicit import check as explicit_check
from bdd_smc.expressions import evaluate
from bdd_smc.fixtures import (
    auth_history_safe_product,
    auth_history_unsafe_product,
    mutex_safe,
    mutex_unsafe,
    railroad_corrected,
    railroad_textbook,
    traffic_history_safe_product,
    traffic_history_unsafe_product,
)
from bdd_smc.model import Model
from bdd_smc.monitor_fixtures import (
    red_preceded_by_yellow,
    traffic_history_safe,
    traffic_history_unsafe,
)
from bdd_smc.monitor import FiniteMonitor
from bdd_smc.monitor_product import ProductResult, build_monitored_product
from bdd_smc.symbolic import check as symbolic_check
from bdd_smc.symbolic import shortest_counterexample
from bdd_smc.textbook_fixtures import traffic_dark, traffic_overlap, traffic_safe

CSV_COLUMNS = (
    "model",
    "milestone",
    "safety_property",
    "explicit_verdict",
    "symbolic_verdict",
    "explicit_reachable_state_count",
    "symbolic_reachable_state_count",
    "cross_check_status",
    "counterexample_exists",
    "counterexample_length",
    "reason",
)

_MUTEX = "The two processes are never in the critical section at the same time."
_LAMPS = "Exactly one lamp is on."
_CROSSING = "The train is not in the crossing while the gate is up."
_YELLOW = "Red is immediately preceded by yellow."
_PIN = "Withdrawal occurs only after an earlier successful PIN."


@dataclass(frozen=True)
class BuiltModel:
    model: Model
    product: ProductResult | None = None


@dataclass(frozen=True)
class CatalogEntry:
    name: str
    milestone: str
    safety_property: str
    build: Callable[[], BuiltModel]


def _plain(factory: Callable[[], Model]) -> Callable[[], BuiltModel]:
    def build() -> BuiltModel:
        return BuiltModel(factory())

    return build


def _named_monitored_product(
    named: Callable[[], Model],
    plant: Callable[[], Model],
    monitor: Callable[[], FiniteMonitor],
) -> Callable[[], BuiltModel]:
    def build() -> BuiltModel:
        model = named()
        product = build_monitored_product(plant(), monitor())
        if product.model != model:
            raise ValueError("monitored product does not match the named product factory")
        return BuiltModel(model, product)

    return build


def default_catalog() -> tuple[CatalogEntry, ...]:
    return (
        CatalogEntry("mutex-safe", "M1-M3", _MUTEX, _plain(mutex_safe)),
        CatalogEntry("mutex-unsafe", "M1-M3", _MUTEX, _plain(mutex_unsafe)),
        CatalogEntry("traffic-safe", "M7", _LAMPS, _plain(traffic_safe)),
        CatalogEntry("traffic-dark", "M7", _LAMPS, _plain(traffic_dark)),
        CatalogEntry("traffic-overlap", "M7", _LAMPS, _plain(traffic_overlap)),
        CatalogEntry("railroad-textbook", "M7", _CROSSING, _plain(railroad_textbook)),
        CatalogEntry("railroad-corrected", "M7", _CROSSING, _plain(railroad_corrected)),
        CatalogEntry(
            "traffic-history-safe",
            "M8",
            _YELLOW,
            _named_monitored_product(
                traffic_history_safe_product, traffic_history_safe, red_preceded_by_yellow
            ),
        ),
        CatalogEntry(
            "traffic-history-unsafe",
            "M8",
            _YELLOW,
            _named_monitored_product(
                traffic_history_unsafe_product, traffic_history_unsafe, red_preceded_by_yellow
            ),
        ),
        CatalogEntry(
            "auth-history-safe",
            "M8",
            _PIN,
            _named_monitored_product(
                auth_history_safe_product, auth_history_safe, pin_history_monitor
            ),
        ),
        CatalogEntry(
            "auth-history-unsafe",
            "M8",
            _PIN,
            _named_monitored_product(
                auth_history_unsafe_product, auth_history_unsafe, pin_history_monitor
            ),
        ),
    )


def export_safety_results(
    csv_path: Path,
    json_path: Path,
    markdown_path: Path,
    *,
    catalog: Sequence[CatalogEntry] | None = None,
    explicit_check: Callable = explicit_check,
    symbolic_check: Callable = symbolic_check,
    shortest_counterexample: Callable = shortest_counterexample,
    cross_check: Callable = compare,
    state_limit: int = 4096,
) -> int:
    """Check each catalog model and write the CSV, JSON, and Markdown report.

    Returns 0 when every row is a clean agreement, and 1 when any model
    errors, the engines disagree, a symbolic failure has no validated trace,
    or writing a file fails. Later models still run after one model fails.
    The presentation report is written from these same rows and traces.
    """
    entries = tuple(default_catalog() if catalog is None else catalog)
    rows: list[dict[str, str]] = []
    documents: list[dict] = []
    failed = False
    for entry in entries:
        row, document, row_failed = _check_entry(
            entry,
            explicit_check=explicit_check,
            symbolic_check=symbolic_check,
            shortest_counterexample=shortest_counterexample,
            cross_check=cross_check,
            state_limit=state_limit,
        )
        rows.append(row)
        if document is not None:
            documents.append(document)
        failed = failed or row_failed
    try:
        _write_csv(csv_path, rows)
        _write_json(json_path, documents)
        _write_markdown(markdown_path, rows, documents)
    except OSError:
        return 1
    return 1 if failed else 0


def _check_entry(
    entry: CatalogEntry,
    *,
    explicit_check: Callable,
    symbolic_check: Callable,
    shortest_counterexample: Callable,
    cross_check: Callable,
    state_limit: int,
) -> tuple[dict[str, str], dict | None, bool]:
    row = {column: "" for column in CSV_COLUMNS}
    row["model"] = entry.name
    row["milestone"] = entry.milestone
    row["safety_property"] = entry.safety_property
    row["counterexample_exists"] = "no"
    try:
        built = entry.build()
        if built.product is not None and built.product.model != built.model:
            raise ValueError("monitored product does not match the named product factory")
    except Exception as exc:
        row["explicit_verdict"] = "ERROR"
        row["symbolic_verdict"] = "ERROR"
        row["cross_check_status"] = "ERROR"
        row["reason"] = f"{type(exc).__name__}: {exc}"
        return row, None, True

    explicit_result, explicit_error = _call_engine(
        lambda: explicit_check(built.model, state_limit=state_limit)
    )
    symbolic_result, symbolic_error = _call_engine(lambda: symbolic_check(built.model))
    if explicit_error is not None:
        row["explicit_verdict"] = "ERROR"
    else:
        row["explicit_verdict"] = explicit_result.result
        row["explicit_reachable_state_count"] = str(len(explicit_result.reachable))
    if symbolic_error is not None:
        row["symbolic_verdict"] = "ERROR"
    else:
        row["symbolic_verdict"] = symbolic_result.result
        row["symbolic_reachable_state_count"] = str(symbolic_result.reachable_state_count)

    reasons: list[str] = []
    if explicit_error is not None:
        reasons.append(f"explicit: {type(explicit_error).__name__}: {explicit_error}")
    if symbolic_error is not None:
        reasons.append(f"symbolic: {type(symbolic_error).__name__}: {symbolic_error}")

    agreed = False
    if explicit_error is None and symbolic_error is None:
        if explicit_result.result == "SKIPPED_LIMIT":
            reasons.append(explicit_result.reason or "explicit state limit exceeded")
        else:
            try:
                cross_check(
                    built.model,
                    explicit_result,
                    symbolic_result,
                    state_limit=state_limit,
                )
            except CrossCheckError as exc:
                reasons.append(str(exc))
                row["cross_check_status"] = "DISAGREE"
            except Exception as exc:
                reasons.append(f"cross-check: {type(exc).__name__}: {exc}")
                row["cross_check_status"] = "ERROR"
            else:
                if explicit_result.result == symbolic_result.result and explicit_result.result in {
                    "PASS",
                    "FAIL",
                }:
                    agreed = True
                    row["cross_check_status"] = "AGREE"
                else:
                    reasons.append(
                        f"verdict mismatch: explicit {explicit_result.result}, "
                        f"symbolic {symbolic_result.result}"
                    )
                    row["cross_check_status"] = "DISAGREE"
    if row["cross_check_status"] == "":
        row["cross_check_status"] = "ERROR"

    document = None
    trace_failed = False
    if symbolic_error is None and symbolic_result.result == "FAIL":
        document, trace_reason = _validated_document(
            entry,
            built,
            shortest_counterexample=shortest_counterexample,
        )
        if trace_reason is not None:
            reasons.append(trace_reason)
            document = None
            trace_failed = True
            row["cross_check_status"] = "ERROR"
        else:
            assert document is not None
            row["counterexample_exists"] = "yes"
            row["counterexample_length"] = str(document["length"])
    elif symbolic_error is None and symbolic_result.result != "PASS" and not reasons:
        reasons.append(f"symbolic verdict {symbolic_result.result}")

    row["reason"] = "; ".join(reason for reason in reasons if reason)
    failed = not agreed or trace_failed or row["cross_check_status"] != "AGREE"
    if symbolic_error is None and symbolic_result.result == "FAIL" and document is None:
        failed = True
    if agreed and symbolic_result.result == "PASS":
        row["counterexample_exists"] = "no"
        row["counterexample_length"] = ""
        row["reason"] = ""
        document = None
    return row, document, failed


def _call_engine(call: Callable) -> tuple[object | None, Exception | None]:
    try:
        return call(), None
    except Exception as exc:
        return None, exc


def _validated_document(
    entry: CatalogEntry,
    built: BuiltModel,
    *,
    shortest_counterexample: Callable,
) -> tuple[dict | None, str | None]:
    try:
        trace = shortest_counterexample(built.model)
    except Exception as exc:
        return None, f"counterexample: {type(exc).__name__}: {exc}"
    if not trace:
        return None, "symbolic FAIL has no validated counterexample"
    reason = _trace_rejection(built.model, trace)
    if reason is not None:
        return None, reason
    states = [
        {name: bit for name, bit in zip(built.model.variables, state, strict=True)}
        for state in trace
    ]
    document: dict = {
        "model": entry.name,
        "milestone": entry.milestone,
        "length": len(trace) - 1,
        "trace": states,
    }
    if built.product is not None:
        try:
            plant_trace, monitor_trace = _project(built.product, trace)
        except KeyError:
            return None, "monitor bits do not decode to a monitor state"
        document["plant_trace"] = plant_trace
        document["monitor_trace"] = monitor_trace
    return document, None


def _trace_rejection(model: Model, trace: tuple[tuple[int, ...], ...]) -> str | None:
    if not trace:
        return "symbolic FAIL has no validated counterexample"
    for state in trace:
        if len(state) != len(model.variables):
            return "counterexample state does not match the model variables"
    environment = dict(zip(model.variables, trace[0], strict=True))
    if evaluate(model.initial, environment) != 1:
        return "counterexample does not start in an initial state"
    for previous, nxt in zip(trace, trace[1:], strict=False):
        if nxt not in model.successors(previous):
            return "counterexample takes a transition that is not enabled"
    if evaluate(model.bad, dict(zip(model.variables, trace[-1], strict=True))) != 1:
        return "counterexample does not end in a bad state"
    return None


def _project(
    product: ProductResult, trace: tuple[tuple[int, ...], ...]
) -> tuple[list[dict[str, int]], list[str]]:
    plant_names = product.plant_variables
    monitor_names = product.monitor_variables
    codes = {code: name for name, code in product.monitor_state_codes.items()}
    plant_trace: list[dict[str, int]] = []
    monitor_trace: list[str] = []
    for state in trace:
        assignment = dict(zip(product.model.variables, state, strict=True))
        plant_trace.append({name: assignment[name] for name in plant_names})
        bits = tuple(assignment[name] for name in monitor_names)
        monitor_trace.append(codes[bits])
    return plant_trace, monitor_trace


def _write_csv(path: Path, rows: Sequence[Mapping[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)


def _write_json(path: Path, documents: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(documents, indent=2) + "\n")


def _write_markdown(path: Path, rows: Sequence[Mapping[str, str]], documents: Sequence[Mapping]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    by_model = {str(document["model"]): document for document in documents}
    lines = [
        "# Safety verification results",
        "",
        "## Summary of verified safety properties",
        "",
        "Each row is one named model checked by the public explicit and symbolic engines.",
        "The safety property is the claim those engines decided.",
        "",
    ]
    seen: set[tuple[str, str]] = set()
    for row in rows:
        label = (row["milestone"], row["safety_property"])
        if label in seen:
            continue
        seen.add(label)
        lines.append(f"- {row['milestone']}: {row['safety_property']}")
    lines.extend(
        [
            "",
            "## Results",
            "",
            _markdown_table(rows),
            "",
            "## Comparison of explicit BFS and symbolic BDD",
            "",
            _engine_comparison(rows),
            "",
        ]
    )
    unsuccessful = [
        row for row in rows if row["cross_check_status"] in {"ERROR", "DISAGREE"}
    ]
    if unsuccessful:
        lines.append("The verification run was not fully successful.")
        lines.append("")
        for row in unsuccessful:
            lines.append(f"- {row['model']}: {row['cross_check_status']}: {row['reason']}")
        lines.append("")
    lines.extend(["## Selected counterexamples", ""])
    if unsuccessful:
        lines.append(
            "Selected traces below are omitted when that model has no validated trace."
        )
        lines.append("")
    else:
        lines.append(
            "The traces below are the validated shortest symbolic counterexamples"
        )
        lines.append(
            "for the unsafe mutex model, the textbook railroad model, and the unsafe"
        )
        lines.append("history-dependent models.")
        lines.append("")
    for name in (
        "mutex-unsafe",
        "railroad-textbook",
        "traffic-history-unsafe",
        "auth-history-unsafe",
    ):
        lines.append(f"### {name}")
        lines.append("")
        document = by_model.get(name)
        if document is None:
            row = next((item for item in rows if item["model"] == name), None)
            if row is not None and row["cross_check_status"] in {"ERROR", "DISAGREE"}:
                lines.append(
                    "No validated trace is available because the run failed for this model."
                )
            else:
                lines.append(
                    "No validated symbolic counterexample was exported for this model."
                )
            lines.append("")
            continue
        lines.append(f"Length in transitions: {document['length']}.")
        lines.append("")
        for index, state in enumerate(document["trace"]):
            lines.append(f"{index}. {_assignment_text(state)}")
        if "plant_trace" in document:
            lines.append("")
            lines.append("Plant projection:")
            for index, state in enumerate(document["plant_trace"]):
                lines.append(f"{index}. {_assignment_text(state)}")
            lines.append("")
            lines.append(
                "Monitor states: " + " -> ".join(str(name) for name in document["monitor_trace"])
            )
        lines.append("")
    lines.extend(
        [
            "## Milestone 7",
            "",
            "Milestone 7 shows the same invariant checker on different transition systems.",
            "The traffic-light models and the railroad models are separate guarded-command",
            "systems. Both are checked as state invariants: a bad condition on the current state.",
            "",
            "## Milestone 8",
            "",
            "Milestone 8 checks regular safety by compiling a finite-state monitor into a product",
            "and then checking that product. The monitor observes the run. The bad condition on",
            "the product is a monitor state, so the history-dependent property becomes an invariant",
            "of the product.",
            "",
            "## Limitations",
            "",
            "A state invariant is a bad condition on the current state. Milestones M1–M7 check",
            "that kind of property directly. A history-dependent regular safety property needs a",
            "finite-state monitor: the monitor reads the run, and the checker looks for a bad",
            "monitor state on the product. Milestone 8 is that second kind of property.",
            "",
            "The results apply to the modeled transition systems, not necessarily to a",
            "real-world implementation.",
            "",
        ]
    )
    if not unsuccessful:
        lines.append("Every exported row finished with an agreeing verdict.")
        lines.append("")
    path.write_text("\n".join(lines))


def _engine_comparison(rows: Sequence[Mapping[str, str]]) -> str:
    if rows and all(row["cross_check_status"] == "AGREE" for row in rows):
        matched = all(
            row["explicit_reachable_state_count"] == row["symbolic_reachable_state_count"]
            for row in rows
        )
        counts = (
            "The explicit reachable-state count matches the symbolic reachable-state count on every row."
            if matched
            else "The engines agreed on the verdict. The reachable-state counts are in the table."
        )
        return (
            "Explicit BFS and symbolic BDD agreed on every model in this export. "
            + counts
        )
    if any(row["cross_check_status"] == "DISAGREE" for row in rows):
        return (
            "Explicit BFS and symbolic BDD disagreed on at least one model. "
            "Rows marked DISAGREE are listed with their reasons below. "
            "Do not read those rows as a completed safety verdict."
        )
    return (
        "One or more models finished with ERROR. "
        "Those rows are listed with their reasons below. "
        "Do not read those rows as a completed safety verdict."
    )


def _markdown_table(rows: Sequence[Mapping[str, str]]) -> str:
    header = "| " + " | ".join(CSV_COLUMNS) + " |"
    separator = "| " + " | ".join("---" for _ in CSV_COLUMNS) + " |"
    body = [
        "| " + " | ".join(_cell(row[column]) for column in CSV_COLUMNS) + " |"
        for row in rows
    ]
    return "\n".join([header, separator, *body])


def _cell(value: str) -> str:
    return value.replace("|", "\\|")


def _assignment_text(state: Mapping[str, int]) -> str:
    return ", ".join(f"{name}={bit}" for name, bit in state.items())
