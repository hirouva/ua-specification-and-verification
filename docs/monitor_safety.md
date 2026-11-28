# Regular safety on a monitored product

The checker still decides one invariant: `G NOT Bad` on a finite Boolean model. A history property is not that invariant on the plant alone. The named history models are the compiled product of a plant and a total deterministic monitor. The CLI prints the product’s raw Boolean tuples. This note says which bits are the plant, which bits are the monitor, and what the two failing traces mean in the plant’s own terms.

Baier and Katoen, *Principles of Model Checking* (MIT Press, 2008). Pages below are the printed pages, not a PDF viewer’s page numbers.

- Definition 3.22, printed p. 112: a safety property is the set of infinite words that have no bad finite prefix. Whether a prefix is bad can depend on the history, not only on the last state.
- Example 3.23, printed pp. 112–113: “red is always preceded immediately by yellow” is a safety property, and it is not the same claim as an invariant on the current lamp colors.
- Definition 4.16, printed p. 165: the product of a transition system and a bad-prefix automaton. The initial product states consume the initial observation. Each later transition consumes the observation of the target state.
- Theorem 4.19, printed p. 167, and Algorithm 5, printed p. 169: a regular safety property holds exactly when that product never reaches an accepting monitor state. A product counterexample projects to a finite bad prefix of the original system.
- Section 6.7, printed pp. 381–421: symbolic checking of a finite transition system encoded with a fixed set of Boolean variables. The textbook’s symbolic image is mostly a backward preimage. This repository uses forward reachability, then a separate shortest-trace walk.
- Example 4.15, printed p. 163: “the drink machine never dispenses more drinks than coins received” is a safety property whose minimal bad prefixes are not a regular language. A finite monitor cannot decide that unbounded balance.

Example 4.14 (printed p. 162) and Example 4.21 (printed pp. 168–169) are the same red-after-yellow rule on a traffic light. The PIN example below is a project monitor. It is motivated by the ATM discussion in §3.3.2 (printed pp. 111–112). It is not the coin-balance property.

## Bit legend

Monitor state `i` is the binary of `i`, least-significant bit first, in `max(1, ceil(log2(|Q|)))` bits. Three monitor states use two bits. State 0 is `(0, 0)`, state 1 is `(1, 0)`, and state 2 is `(0, 1)`.

`traffic-history-safe` and `traffic-history-unsafe` use five bits:

| Position | Name | Meaning |
|---|---|---|
| 0 | `red` | plant lamp |
| 1 | `yellow` | plant lamp |
| 2 | `green` | plant lamp |
| 3 | `traffic_b0` | monitor bit 0 |
| 4 | `traffic_b1` | monitor bit 1 |

| Monitor state | Bits `(traffic_b0, traffic_b1)` |
|---|---|
| `NO_PREVIOUS_YELLOW` | `(0, 0)` |
| `PREVIOUS_YELLOW` | `(1, 0)` |
| `BAD` | `(0, 1)` |

`auth-history-safe` and `auth-history-unsafe` use four bits:

| Position | Name | Meaning |
|---|---|---|
| 0 | `pin_ok` | plant: a PIN success is visible now |
| 1 | `withdraw` | plant: a withdrawal is visible now |
| 2 | `pin_b0` | monitor bit 0 |
| 3 | `pin_b1` | monitor bit 1 |

| Monitor state | Bits `(pin_b0, pin_b1)` |
|---|---|
| `NOT_AUTHENTICATED` | `(0, 0)` |
| `AUTHENTICATED` | `(1, 0)` |
| `BAD` | `(0, 1)` |

The monitor reads the target state’s observation, including the initial state before any command runs. `BAD` stays `BAD`.

## Traffic: red must follow yellow

The plant is a project encoding, not Figure 4.6. Lamps are mutually exclusive. The safe plant cycles green, yellow, red, green. The unsafe plant adds a command from green straight to red. On the plant alone, the ordinary exactly-one-lamp predicate still passes for that shortcut: every reachable plant state has one lamp on. The history product fails, because the monitor has not seen yellow immediately before that red.

`--engine both` on `traffic-history-safe` prints `PASS` and `Engines agree: YES`, and no trace.

`--engine both` on `traffic-history-unsafe` prints `FAIL`, then `Engines agree: YES`, then this product trace:

```text
(0, 0, 1, 0, 0) -> (1, 0, 0, 0, 1)
```

Projected onto the plant colors and the monitor state:

```text
(green, NO_PREVIOUS_YELLOW) -> (red, BAD)
```

Green is `(red, yellow, green) = (0, 0, 1)` with monitor `(0, 0)`. Red is `(1, 0, 0)` with monitor `BAD` `(0, 1)`.

## PIN: a withdrawal needs an earlier success

The safe plant can raise `pin_ok`, then later withdraw. The unsafe plant withdraws from idle, with `pin_ok` still false. Same-step PIN and withdrawal is also a violation in the monitor; that plant is a test helper and is not a CLI name.

`--engine both` on `auth-history-safe` prints `PASS` and `Engines agree: YES`, and no trace.

`--engine both` on `auth-history-unsafe` prints `FAIL`, then `Engines agree: YES`, then this product trace:

```text
(0, 0, 0, 0) -> (0, 1, 0, 1)
```

Projected:

```text
(pin_ok=0, withdraw=0, NOT_AUTHENTICATED) -> (pin_ok=0, withdraw=1, BAD)
```

## Limits

1. An execution may be arbitrarily long. The monitor memory stays the finite set of states chosen when the monitor is built.
2. That set is chosen by the user, up to ordinary finite limits on the product.
3. There is no translation from LTL into a monitor.
4. The public monitor is a total deterministic table supplied by the user. The construction does not determinize an NFA. The textbook’s general product allows a nondeterministic bad-prefix automaton; deterministic monitors are this project’s restriction.
5. A finite Boolean counter could track a bounded coin balance. A pass on that bounded model would not prove the unbounded balance in Example 4.15.
6. A fixed-width encoding of one finite product does not say that every BDD method is limited to finite-state systems.
7. The compiled product has one command for each plant command (and the implicit stutter), each monitor state, and each observation pattern. Its size grows with the number of monitor states, the number of observation patterns, and the number of plant commands.
