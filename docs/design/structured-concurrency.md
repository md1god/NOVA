# Structured concurrency and synchronization foundation (U13-1)

This note records the bounded concurrency layer added in `src/nova/concurrency.py`.
It is a host-side Python library layer for graph programs and tools; it is not
NOVA Text syntax, not a Core graph operation, and not a WASM/browser runtime
feature. The design follows the U3-2 atomic-ordering subset and C9/C6 error
categories.

## Structured scopes

`Scope` owns every task spawned through `scope.spawn(fn, *args, ...)`:

- `spawn` is legal only while the scope is active and enforces a task limit
  (default 256) and unique task names.
- Leaving the scope (`__exit__`) always joins every spawned task before control
  returns. A task thread is never detached or left running behind the scope.
- A task failure cancels the shared `CancellationToken`, which cancels sibling
  tasks at their next checkpoint. The scope then joins all siblings and
  propagates the root-cause exception, preferring a non-cancellation error over
  a sibling's `nova.cancellation.cancelled` error.
- An exception from the scope body cancels all tasks and is re-raised after the
  join. A scope cannot be re-entered, and entering a scope whose parent token is
  already cancelled fails closed with `nova.cancellation.cancelled`.

Cancellation is cooperative. Python threads cannot be killed safely, so a task
that never calls `check()`, receives from a channel, acquires a semaphore, or
otherwise observes its token keeps running until it returns; the scope still
joins it.

## Channels and synchronization

- `Channel(capacity)` is a bounded FIFO (`1..65536`). `send`/`recv` block with
  optional timeouts and cancellation checks; `try_send`/`try_recv` are
  non-blocking. `close()` wakes waiters and is idempotent; buffered items remain
  drainable, then receives raise `ChannelClosedError`. Sending to a closed
  channel fails closed.
- `Mutex` is non-reentrant and tracks its owning thread. Releasing an unlocked
  mutex or releasing from a non-owner fails closed with an execution error.
  Non-blocking and timeout acquire are supported.
- `Semaphore(permits)` is a bounded counting semaphore; over-release and
  out-of-range requests fail closed, and blocked `acquire` supports timeout and
  cancellation.
- `AtomicInt` is a bounded signed 64-bit integer with `load`, `store`,
  `exchange`, `compare_and_swap`, and `fetch_add`. Ordering arguments use the
  `AtomicOrdering` enum and the U3-2 load/store/RMW legality sets. Bounds or
  ordering violations fail closed; `fetch_add` overflow/underflow leaves the
  value unchanged. In this host library operations are serialized with a host
  lock, so correctness here is not a memory-model proof for JIT or native
  backends.

## Async bridge

`gather_ordered(awaitables)` awaits results in input order and cancels siblings
on the first failure before re-raising. `run_async(awaitable)` runs one
awaitable on a private event loop. No persistent event loop, task scheduler, or
process supervision is provided.

## Limits and non-goals

- No Core graph syntax, effect declaration, WASM lowering, or browser runtime.
- No dependency-aware graph scheduler (U13-2), CPU worker pool/race detector
  (U13-3), GPU scheduler (U13-4), or distributed execution (U13-5).
- No determinism guarantee across host thread schedules; deterministic ordering
  is limited to channel FIFO order, gather result order, and explicit locks.
- No timeouts that kill threads; timeouts only bound waits and join probes.
