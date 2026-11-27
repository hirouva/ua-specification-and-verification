# Traffic-light case study

These models are guarded-command encodings of the traffic-signal propositions in Baier and Katoen, *Principles of Model Checking*, Example 3.23 (printed pp. 112–113). The textbook states the propositions `red`, `yellow`, and `green` and the two requirements that at least one lamp is on and that at most one lamp is on. It does not draw these commands, this three-step cycle, or these fault commands.

Variables are ordered `red`, `yellow`, `green`. A bit is 1 when that lamp is lit. The bad predicate is the negation of “at least one lamp and at most one lamp.”

| Name | Commands | Checker result |
|---|---|---|
| `traffic-safe` | `green_to_yellow`, `yellow_to_red`, `red_to_green` | `PASS` |
| `traffic-dark` | the safe cycle, plus `green_to_dark` | `FAIL` |
| `traffic-overlap` | the safe cycle, plus `green_to_red_yellow` | `FAIL` |

Every model starts with only green lit. The safe commands are the only moves on that cycle: green to yellow, yellow to red, and red to green. Each unsafe model keeps those commands and adds one fault from green. `green_to_dark` sets every lamp off. `green_to_red_yellow` sets red and yellow on and green off.

This is not the German traffic light of Example 4.18, which has a physical red-and-yellow phase.
