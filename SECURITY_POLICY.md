# Security Policy for BB84/OTP Enforcement
This document describes how the application enforces security around the simulated BB84 QKD + OTP step for each banking operation. In this release, a fixed per-operation policy is enforced. Global mode flags are not used. The quantum code remains unchanged.

## Overview

- The application uses a simulated BB84 key exchange to derive key bits and a one-time pad (OTP) to encrypt a small log message per operation.
  - The core quantum code in `app/services/crypto.py` remains unchanged. It returns logs and a ciphertext (hex) when a key is successfully gathered.
  - The API routes in `app/routes.py` read the result and enforce the fixed per-operation policy documented below.

## Per-Operation Policy (Summary)

- **Login**: Attempt BB84 once, retry up to 2 times on failure; if still failing, deny login (no session created).
- **Balance**: On first failure, return balance with a security warning and increment a session counter; on repeated failures in the same session, block the response and force logout.
- **Transfer**: Attempt BB84 once, retry up to 2 times; if still failing, block the transfer before moving any funds and force logout.

## Per-Operation Policy Types and Mechanics

- **Retry-Then-Block** (used for `POST /login`)
  - Tries the BB84 exchange once, then up to 2 automatic retries (total attempts: 3).
  - If all attempts fail (no ciphertext), the operation is denied. For login, no session is created.
  - Implemented in `app/routes.py` within `api_login()` using `secure_exchange()` from `app/services/crypto.py`.

- **Audit-First, Then Soft-Block** (used for `POST /balance`)
  - First BB84 failure in a session: operation is allowed with a security warning; increments `session['qkd_balance_fail_count']`.
  - Subsequent failure in the same session (counter ≥ 2): response is blocked and the user is forced to log out to require a fresh handshake.
  - On success, the session counter is reset to 0.
  - Implemented in `app/routes.py` within `api_balance()`; the UI banner reflects warnings/errors via responses consumed by `app/static/app.js`.

- **Retry-Then-Strict** (used for `POST /transfer`)
  - Tries the BB84 exchange once, then up to 2 automatic retries (total attempts: 3).
  - If still failing, the transfer is blocked BEFORE any funds move and the user is forced to log out.
  - Implemented in `app/routes.py` within `api_transfer()`; the debit/credit happens only after a successful secure exchange.

## Endpoint Behavior

- **Login** (`POST /login`)
  - audit: login proceeds regardless; logs include BB84 results.

- **Balance** (`POST /balance`)
  - audit: balance is returned along with BB84 logs.
  - strict / retry_strict: if BB84 fails, balance is not revealed; an error message is returned.

- **Transfer** (`POST /transfer`)
  - audit: transfer proceeds; BB84 logs attached.
  - strict / retry_strict: if BB84 fails, the transfer is blocked before any funds move.

## Rationale

- This design keeps the quantum implementation unchanged while allowing you to demonstrate different operational postures:
  - Visibility (audit),
  - Prevention (strict),
  - Resilience (retry_strict).
- For finance, value-moving operations (transfers) should be protected most strongly (block if secure channel cannot be established), while read-only operations can start in audit mode and escalate if repeated failures occur.

## Demo Guidance

- Start the app normally to showcase flows with BB84 logs.
- Increase the "Simulate Eve" intercept probability in the UI to demonstrate prevention and escalation under unstable channels.
- Observe that transfers are blocked when key establishment fails, logins may be denied after retries, and balance requests first warn then escalate to block with logout on repeated failures.

---

## Per-Operation Policy (Implemented)

The application currently enforces the following behavior per endpoint, independent of the global flags above. The BB84/OTP logic remains unchanged; only the route decisions differ by operation.

- **Login (retry-then-block)**
  - The server attempts BB84 once, then up to 2 automatic retries if key establishment fails.
  - If all attempts fail, login is denied and the session is not created.

- **Balance (audit-first, then soft-block)**
  - On the first BB84 failure during this session, the balance is returned but a security warning is emitted and a session counter is incremented.
  - On subsequent failures (counter ≥ 2), the balance is blocked for the session and the user is forced to log out to require a fresh handshake.
  - On success, the session counter is reset.

- **Transfer (retry-then-strict)**
  - The server attempts BB84 once, then up to 2 automatic retries.
  - If key establishment still fails, the transfer is blocked BEFORE any funds move.

### Session-Level Signals

- The server tracks a session counter `qkd_balance_fail_count` to decide when to escalate from warning to soft-block for balance inquiries.
- These counters reset on successful key establishment.

### Notes for Faculty Demo

- Increase "Simulate Eve" intercept probability on the dashboard to provoke BB84 failures.
- Show that:
  - Logins may be denied when BB84 repeatedly fails.
  - Balance sometimes returns with a security warning (first failure), then blocks and forces logout on repeated failures within the same session.
  - Transfers do not execute unless the BB84 key can be established.
