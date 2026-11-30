# Hints

## Choosing a State and Time Representation

There are two natural ways to model the stopwatch's elapsed time and laps:

### 1. Cumulative Total with a Lap-Start Offset

Store the total elapsed time (`elapsed`) in integer seconds together with the total at which the current lap began (`lapStart`), a slice of completed lap durations (`laps []int`), and the current state (`"ready"`, `"running"`, `"stopped"`):

- `AdvanceTime(by)` adds seconds to `elapsed` only while running.
- `Total()` reads `elapsed` directly in $O(1)$ time.
- `CurrentLap()` computes `elapsed - lapStart` on demand.
- `Lap()` appends `elapsed - lapStart` to `laps` and sets `lapStart = elapsed`.

### 2. Direct Current-Lap Counter with On-Demand Total

Store only the active lap (`currentLap`, e.g. as a `time.Duration`), the slice of completed laps (`laps []time.Duration`), and a typed state enum (`uint8` with a `String()` method):

- `AdvanceTime(by)` adds directly to `currentLap` only while running.
- `CurrentLap()` formats `currentLap` directly with no subtraction.
- `Lap()` appends `currentLap` to `laps` and resets `currentLap = 0`.
- `Total()` sums `laps` plus `currentLap` on demand in $O(L)$ time, where $L$ is the number of completed laps.

## Worked Example

Trace the sequence `New()` → `Start()` → `AdvanceTime("00:00:22")` → `Lap()` → `AdvanceTime("00:00:33")` → `Stop()` through both representations:

| Operation | Cumulative + Offset (`elapsed`, `lapStart`, `laps`) | Direct Lap Counter (`currentLap`, `laps`) |
| --- | --- | --- |
| `New()` | `elapsed=0`, `lapStart=0`, `laps=[]`, `state="ready"` | `currentLap=0s`, `laps=[]`, `state=ready` |
| `Start()` | `elapsed=0`, `lapStart=0`, `laps=[]`, `state="running"` | `currentLap=0s`, `laps=[]`, `state=running` |
| `AdvanceTime("00:00:22")` | `elapsed=22`, `lapStart=0`, `laps=[]` | `currentLap=22s`, `laps=[]` |
| `Lap()` | `elapsed=22`, `lapStart=22`, `laps=[22]` | `currentLap=0s`, `laps=[22s]` |
| `AdvanceTime("00:00:33")` | `elapsed=55`, `lapStart=22`, `laps=[22]` | `currentLap=33s`, `laps=[22s]` |
| `Stop()` | `state="stopped"` | `state=stopped` |

At the end of this sequence, both models produce the same observable outputs:

- `CurrentLap()` → `"00:00:33"` (`55 - 22 = 33` vs. `currentLap = 33s`)
- `Total()` → `"00:00:55"` (`elapsed = 55` vs. `22s + 33s = 55s`)
- `PreviousLaps()` → `["00:00:22"]`

## Trade-offs

- **Clarity**: The direct lap counter makes `CurrentLap()` and `Lap()` simpler because there is no `elapsed - lapStart` offset to maintain. Pairing `time.Duration` with a typed `uint8` state enum also avoids raw state strings and redundant boolean flags.
- **Extra work and memory**: `Total()` in the direct lap counter does $O(L)$ work summing `laps` on every call instead of an $O(1)$ field read—negligible for typical lap counts, but measurable if `Total()` is called frequently after thousands of laps. In memory, `time.Duration` (`int64` nanoseconds) matches a 64-bit `int` on 64-bit systems, while a `uint8` state is smaller than a 16-byte Go `string` header.
