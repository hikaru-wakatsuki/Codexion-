*This project was created as part of the 42 curriculum by hwakatsu.*

# Codexion

Codexion is a POSIX threads simulation in which multiple coders compete for
shared USB dongles. Each coder needs two dongles before compiling, releases
them afterward, and then moves through debugging and refactoring states.

The project demonstrates:

- mutex-protected shared state
- global lock ordering for deadlock prevention
- per-dongle FIFO and EDF request scheduling
- a min-heap priority queue
- a monitor thread for burnout and completion detection
- serialized logging across concurrent threads

## Simulation Model

Each coder runs in its own thread and repeatedly performs this cycle:

```text
WAITING → COMPILING → DEBUGGING → REFACTORING → WAITING
```

A coder must own both adjacent dongles before entering `COMPILING`. The
simulation stops when a coder reaches its burnout deadline or when every coder
has completed the required number of compiles.

## Concurrency Design

### Ordered acquisition

`set_order` sorts the two dongles by index. Every coder locks the lower-indexed
dongle mutex first and the higher-indexed mutex second. Using one global lock
order removes the circular-wait condition required for deadlock.

The ownership check happens while both mutexes are held. A coder claims the
pair only when both dongles are available, both cooldowns have expired, and no
higher-priority request is waiting for either dongle.

### Shared-state protection

| Mutex | Protected state |
|---|---|
| `dongle->mutex` | owner, cooldown deadline, local sequence, wait queue |
| `coder->state_mutex` | last compile start time, compile count |
| `sim->stop_mutex` | simulation stop flag |
| `sim->finish_mutex` | number of completed coders |
| `sim->log_mutex` | log output |

### Scheduling

Each dongle stores pending requests in a min-heap.

- **FIFO** compares the per-dongle arrival sequence.
- **EDF** first compares the coder's burnout deadline, then uses arrival
  sequence and coder ID as tie-breakers.

Initial request sequence values stagger the first round of contention. Later
requests receive increasing sequence values from the individual dongle.
Scheduling is applied independently to each dongle; acquiring a pair still
requires the same coder to be eligible for both resources.

### Monitoring

The monitor thread checks two conditions:

1. whether every coder reached the required compile count
2. whether a coder exceeded `time_to_burnout` since its last compile start

The loop requests a 1 ms sleep between checks. Actual timing depends on OS
scheduling and timer resolution.

## Priority Queue

`src/heap.c` implements a binary min-heap. `push_request` and `pop_request`
restore heap order with shift-up and shift-down operations, giving O(log n)
insertion and removal.

Each dongle is shared by at most two coders, but the heap keeps scheduling
policy separate from the resource-acquisition logic.

## Build and Run

```bash
make
```

The project is compiled with `-Wall -Wextra -Werror -pthread`.

```text
./codexion number_of_coders time_to_burnout time_to_compile \
  time_to_debug time_to_refactor number_of_compiles_required \
  dongle_cooldown scheduler
```

All time values are milliseconds. `scheduler` must be `fifo` or `edf`.

Example:

```bash
./codexion 5 1200 200 100 100 4 50 edf
```

Log lines use this format:

```text
timestamp_ms coder_id message
```

Possible state messages are `has taken a dongle`, `is compiling`,
`is debugging`, `is refactoring`, and `burned out`.

## Tests

The black-box test suite builds the executable and checks:

- invalid argument rejection
- single-coder burnout
- FIFO completion counts
- EDF completion counts
- two dongle acquisitions for every compile
- monotonic log timestamps and expected log format

```bash
python3 tests/test_codexion.py
```

The tests use Python's standard `unittest` module and do not add a runtime
dependency to the C program.

## Limitations

- FIFO and EDF define per-dongle request priority. They reduce unfair
  acquisition order but do not constitute a formal guarantee that no coder can
  burn out under every timing configuration.
- The implementation uses short polling sleeps while waiting for resources
  and while monitoring state; it does not use condition variables.
- Timing is based on `gettimeofday` and is affected by OS scheduling and timer
  resolution.
- The included tests validate observable behavior for representative inputs.
  They are not a proof of all possible thread interleavings.

## Project Structure

| File | Responsibility |
|---|---|
| `src/coder_routine.c` | coder state cycle and completion counting |
| `src/dongles.c` | request creation, lock ordering, release and cooldown |
| `src/dongles_utils.c` | priority checks and atomic pair acquisition |
| `src/heap.c` | request priority queue |
| `src/monitor_routine.c` | burnout and completion monitoring |
| `src/sim_control.c` | initialization, stop state, cleanup |
| `src/threads_control.c` | thread creation and joining |
| `src/parse_args.c` | CLI validation |

## AI Assistance

AI was used as a design and review aid for discussions about lock ordering,
mutex coverage, heap operations, scheduling trade-offs, and documentation.
The final implementation decisions and validation remained the author's
responsibility.
