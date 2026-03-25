# YNCN DDLP Backend Challenge
**Eshal Waseem** · March 24, 2026

---

## Overview

A simplified digital banking module written in Python. It manages user accounts, processes transactions, and maintains a full audit trail — all in memory, no database or UI required.

The system is split across two files:

- `bank.py` — core logic: `Transaction`, `BankAccount`, and `BankSystem` classes
- `test_bank.py` — full test suite using pytest (~55 tests across 8 test classes)

---

## Running the tests

```bash
# set your Python version (3.11.5 recommended)
pyenv shell 3.11.5

# install pytest
pip install pytest

# run the suite
python -m pytest test_bank.py -v
```

---

## Design decisions

### Three-layer architecture

I split responsibility across three classes rather than one monolithic object:

- **`Transaction`** — a pure data record. Holds the type, amount, balance after, timestamp, description, and a UUID. It doesn't know anything about accounts.
- **`BankAccount`** — owns a single account's state and enforces rules at the individual account level (is it active? does it have enough funds?).
- **`BankSystem`** — acts as the central registry. It's the only class that orchestrates multi-account operations like transfers.

This separation means account-level rules and system-level rules don't bleed into each other, which keeps things testable and easy to extend.

### Decimal for amount validation

All amounts go through `Decimal(str(amount))` before any arithmetic. This catches a surprisingly wide range of bad input in one place — NaN, infinity, strings, `None`, booleans — and it also sidesteps the classic floating point drift problem (repeated `0.1` additions summing to `0.9999...` instead of `1.0`).

### Custom exceptions over generic ones

Each failure mode has its own exception class (`AccountNotFoundError`, `AccountClosedError`, `InsufficientFundsError`, `InvalidAmountError`, `AccountAlreadyExistsError`, `InvalidAccountError`). In a real system you'd want calling code to handle these differently — you don't want a "wrong amount" error and a "wrong account" error to look the same at the API layer.

### Atomic transfers with rollback

Transfers debit the sender first, then credit the receiver. If the credit step fails for any reason, the debit is reversed. I also handle the case where the rollback itself fails — rather than swallowing that silently, it raises a `RuntimeError` that explicitly flags a potential inconsistency. In production this is the kind of thing you'd want to page someone for.

### Transaction history returned as a copy

`get_transaction_history()` returns `list(self._transactions)` — a shallow copy. The internal log is never exposed directly, so external code can't accidentally mutate it.

### Closing accounts requires a zero balance

An account can only be closed when its balance is exactly `$0.00`. This is a deliberate rule — in a real banking context you'd never want to silently close an account that still holds funds.

---

## Edge cases

### Amount validation

| Case | What happens |
|---|---|
| `amount = 0` | `InvalidAmountError` — zero is never a valid transaction amount |
| `amount < 0` | `InvalidAmountError` — negative amounts rejected across all operations |
| `amount = float('nan')` | `InvalidAmountError` — caught by `Decimal` coercion |
| `amount = float('inf')` | `InvalidAmountError` — caught by `Decimal.is_finite()` check |
| `amount = "one hundred"` | `InvalidAmountError` — string coercion to `Decimal` raises `InvalidOperation` |
| `amount = None` | `InvalidAmountError` — `str(None)` → `"None"` → `Decimal` raises |
| `amount = True / False` | `InvalidAmountError` — booleans are subclasses of `int` in Python but are rejected before arithmetic |
| Initial balance is negative | `InvalidAmountError` — caught at account creation, `allow_zero=True` but still rejects negatives |

### Account management

| Case | What happens |
|---|---|
| Duplicate `account_id` | `AccountAlreadyExistsError` |
| Empty or whitespace-only `account_id` | `InvalidAccountError` — stripped first, then validated |
| Empty or whitespace-only `owner` | `InvalidAccountError` |
| Account not found | `AccountNotFoundError` — raised by `get_account()`, which all other system methods call first |
| Operating on a closed account | `AccountClosedError` — `_check_active()` is called at the start of every mutating method |
| Closing an already-closed account | `AccountClosedError` |
| Closing an account with a non-zero balance | `InvalidAmountError` — balance must be drained first |

### Withdrawals

| Case | What happens |
|---|---|
| Withdraw more than available balance | `InsufficientFundsError` with exact requested vs available amounts in the message |
| Withdraw exact balance | Succeeds — balance lands at `$0.00` |
| Failed withdrawal | Balance is left completely unchanged — the guard check runs before any state mutation |

### Transfers

| Case | What happens |
|---|---|
| Transfer to self | Caught immediately — `from_account_id == to_account_id` before any account lookup |
| Sender doesn't exist | `AccountNotFoundError` |
| Receiver doesn't exist | `AccountNotFoundError` |
| Sender is closed | `AccountClosedError` — both accounts checked before any balance changes |
| Receiver is closed | `AccountClosedError` — same, caught before the debit even happens |
| Sender has insufficient funds | `InsufficientFundsError` — no money moves |
| Credit step fails mid-transfer | Debit is rolled back, sender balance restored |
| Rollback also fails | `RuntimeError` explicitly flags the inconsistency rather than hiding it |

---

## What I'd add with more time

- **Thread safety** — the in-memory `dict` and balance mutations aren't thread-safe. In a real system you'd wrap balance updates in locks or use a database transaction.
- **Transaction types on transfer** — currently transfers log as `WITHDRAWAL` on the sender side and `DEPOSIT` on the receiver side. Adding `TRANSFER_OUT` / `TRANSFER_IN` types (which are already defined in the `TransactionType` enum) would make the history cleaner.
- **Pagination on history** — for accounts with thousands of transactions, returning the full list every time isn't practical.
- **Persistence** — swapping the in-memory `dict` for a database-backed store would be the natural next step, and the `BankSystem` registry layer is designed to make that swap relatively contained.
