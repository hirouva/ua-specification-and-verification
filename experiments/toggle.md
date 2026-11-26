# toggle_n measurements

The files beside this note come from one run of:

```text
.venv/bin/python -m bdd_smc benchmark toggle --sizes 4,6,8,10,12 --out experiments/results/toggle.csv
```

`experiments/results/toggle.csv` stores the three measured runs. One warmup run per size and engine was discarded and is recorded only in `experiments/results/toggle.meta.json`. No row has verdict `SKIPPED_LIMIT`. Every recorded verdict is `FAIL`, with reachable state counts 16, 64, 256, 1024, and 4096.

## Clocks

`compile_seconds` is the symbolic clock for building the initial condition, the `Bad` predicate, and the transition relation together. Those three pieces share one compilation interval. On every symbolic row the transition relation's node count is filled in (`transition_bdd_node_count` is 21, 33, 45, 57, and 69 for `n` = 4, 6, 8, 10, and 12). A missing node count is left blank. That count is the size of the relation after it has been built. Building it is inside `compile_seconds`. The same relation is then used while the fixed point runs.

`fixed_point_seconds` is the symbolic clock for the least-fixed-point iteration through the safety verdict. Image computation and the final `Bad` test sit in this interval. It is the wall-clock time of that iteration, separate from the node count of the diagram that the iteration finishes with.

`runtime_seconds` is an independent wall-clock interval. For the symbolic engine it runs from the start of compilation through the verdict. It is its own measurement. For the explicit engine, `runtime_seconds` is the breadth-first search only. The explicit rows leave `compile_seconds` and `fixed_point_seconds` empty.

The runtime plot compares those documented totals for the two engines. The explicit total is BFS only. The symbolic total includes compilation of the initial condition, `Bad`, and the transition relation, then the fixed point.

## What the medians show

Medians are the middle of the three measured values already stored in the CSV.

Median `runtime_seconds` against `n`:

| n | explicit | symbolic |
| --- | --- | --- |
| 4 | 7.262500002980232e-05 | 0.0019395829876884818 |
| 6 | 0.0004482079530134797 | 0.0007072500884532928 |
| 8 | 0.002118875039741397 | 0.0007482920773327351 |
| 10 | 0.012086583068594337 | 0.0008027500007301569 |
| 12 | 0.06286299997009337 | 0.0008917079539969563 |

At `n` = 4 and `n` = 6 the explicit median is the smaller of the two totals. At `n` = 8, 10, and 12 the symbolic median is the smaller of the two totals. The runtime figure is `experiments/results/toggle_runtime.png`, drawn by matplotlib from the CSV.

## Reachable BDD size, transition cost, and fixed-point time

The finished reachable set of `toggle_n` is the constant true function over the current-state variables. Every symbolic row records `reachable_bdd_node_count` 1, so the median reachable node count is 1 at each reachable state count 16, 64, 256, 1024, and 4096. That series is `experiments/results/toggle_reachable_nodes.png`. The node count stays flat while `2^n` grows from 16 to 4096. A flat node count of the finished set is compression of the answer. The iteration can still be the expensive part of the check: the transition relation has to be applied until the fixed point, and `fixed_point_seconds` is that wall time. For `n` = 12 the three recorded fixed-point times are 0.00012012501247227192, 0.00010116701014339924, and 0.00011516595259308815, while the reachable diagram stays at 1 node. The transition diagram is larger and grows with `n` (21 nodes at `n` = 4, 69 nodes at `n` = 12). Its construction is inside `compile_seconds`; using it belongs to the fixed point.

## Scope of the comparison

Only the interleaved variable order was used (`variable_order` is `interleaved` in the sidecar). `toggle_n` is a favorable compact reachable set: every valuation is reachable, and the finished reachable BDD is the constant true function. Another fixed variable order can change node counts while the verdict stays `FAIL`. These medians describe this model under this order. They are the comparison the CSV supports for the documented totals above.
