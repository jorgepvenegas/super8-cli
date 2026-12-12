# Surgical mode: standards

The standard: a stranger reads one file and knows what it does, what it needs, and how it fails. Enforce with tools first, review second.

## Automatic floor

- Build, lint, type check, and tests pass with zero warnings and zero suppressed diagnostics in scope.
- Strict mode where the ecosystem has one: TypeScript `strict`, `mypy --strict` or pyright strict, `-Wall -Wextra -Werror`, clippy `-D warnings`, `go vet` plus `staticcheck`.
- No new `type: ignore`, `@ts-ignore`, `eslint-disable`, `# noqa`, `#[allow(...)]`, or equivalent. Remove existing ones in scope by fixing the cause.
- No dead code, commented-out code, or unused exports.

## Shape

- A function does one job at one level of abstraction and fits on a screen (~40 lines).
- A file has one reason to exist and fits in a review (~300 lines).
- Names state intent, units, side effects, and failure modes. No abbreviations that need a legend.
- Boolean parameters do not switch behavior; split the function or use an enum.
- No hidden I/O, time, randomness, or global state inside pure-looking code.

## Boundaries

- Dependencies point one way. No cycles. No layer skips.
- One source of truth per fact. Derived data is computed, not mirrored.
- Invalid states are unrepresentable in types or rejected at the single entry boundary.
- Effects live at the edges: parse at entry, return decisions, perform effects once.

## Errors

- Every error is handled, propagated, or deliberately discarded with a reason.
- No empty catch, no `except Exception: pass`, no bare `unwrap` or `panic` on untrusted input.
- Failures say what failed, where, and what to do next. No secrets or unbounded payloads in messages.

## Comments and docs

- Comments explain non-obvious why: constraints, workarounds, invariants, trade-offs.
- No comment restates the code, narrates a change, or serves as a changelog.
- Public contracts document inputs, outputs, errors, and side effects. Stale docs are deleted.

## Tests

- Tests assert observable behavior, not internal calls.
- A test that cannot fail is deleted.
- One behavior per test; the name states the behavior and the condition.
- No sleeps; use deterministic clocks, fakes, and explicit synchronization.
