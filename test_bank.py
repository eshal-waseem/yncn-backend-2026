"""
test_bank.py
------------
Comprehensive test suite for the simplified digital banking system.

Covers all core functionality and edge cases across:
  - Account creation and validation
  - Deposits and withdrawals
  - Transfers (including atomic rollback)
  - Transaction history integrity
  - Closed account restrictions
  - Amount validation (including floating point, NaN, infinity)

Run with:
    python -m pytest test_bank.py -v

Author: Eshal Waseem
Date: March 24, 2026
"""

import math
import pytest
from bank import (
    BankSystem,
    BankAccount,
    Transaction,
    TransactionType,
    AccountStatus,
    AccountNotFoundError,
    AccountClosedError,
    InsufficientFundsError,
    InvalidAmountError,
    AccountAlreadyExistsError,
    InvalidAccountError,
)


# ===========================================================================
# Fixtures
# ===========================================================================

@pytest.fixture
def bank():
    """Returns a fresh BankSystem instance for each test."""
    return BankSystem()


@pytest.fixture
def account(bank):
    """Returns a single active account with a $500 opening balance."""
    return bank.create_account("ACC001", "Eshal Waseem", 500.0)


@pytest.fixture
def two_accounts(bank):
    """Returns a tuple of two funded accounts for transfer tests."""
    sender   = bank.create_account("SEND001", "Eshal Waseem", 1000.0)
    receiver = bank.create_account("RECV001", "Zeeniya Waseem",    200.0)
    return sender, receiver


# ===========================================================================
# 1. Account creation
# ===========================================================================

class TestAccountCreation:

    def test_create_account_success(self, bank):
        acc = bank.create_account("A1", "Test User", 100.0)
        assert acc.account_id == "A1"
        assert acc.owner == "Test User"
        assert acc.balance == 100.0
        assert acc.is_active

    def test_create_account_zero_balance(self, bank):
        acc = bank.create_account("A2", "Test User")
        assert acc.balance == 0.0

    def test_create_account_strips_whitespace(self, bank):
        acc = bank.create_account("  A3  ", "  Test User  ")
        assert acc.account_id == "A3"
        assert acc.owner == "Test User"

    def test_create_duplicate_account_raises(self, bank):
        bank.create_account("DUP", "First User")
        with pytest.raises(AccountAlreadyExistsError):
            bank.create_account("DUP", "Second User")

    def test_create_account_empty_id_raises(self, bank):
        with pytest.raises(InvalidAccountError):
            bank.create_account("", "Test User")

    def test_create_account_whitespace_id_raises(self, bank):
        with pytest.raises(InvalidAccountError):
            bank.create_account("   ", "Test User")

    def test_create_account_empty_owner_raises(self, bank):
        with pytest.raises(InvalidAccountError):
            bank.create_account("A4", "")

    def test_create_account_negative_balance_raises(self, bank):
        with pytest.raises(InvalidAmountError):
            bank.create_account("A5", "Test User", -50.0)

    def test_opening_deposit_logged(self, bank):
        acc = bank.create_account("A6", "Test User", 250.0)
        history = acc.get_transaction_history()
        assert len(history) == 1
        assert history[0].transaction_type == TransactionType.DEPOSIT
        assert history[0].amount == 250.0
        assert history[0].description == "Account opening deposit"

    def test_zero_balance_no_transaction_logged(self, bank):
        acc = bank.create_account("A7", "Test User", 0.0)
        assert len(acc.get_transaction_history()) == 0


# ===========================================================================
# 2. Account retrieval and balance
# ===========================================================================

class TestAccountRetrieval:

    def test_get_account_success(self, bank, account):
        fetched = bank.get_account("ACC001")
        assert fetched is account

    def test_get_account_not_found_raises(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.get_account("NONEXISTENT")

    def test_get_balance(self, bank, account):
        assert bank.get_balance("ACC001") == 500.0

    def test_get_balance_not_found_raises(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.get_balance("GHOST")


# ===========================================================================
# 3. Deposits
# ===========================================================================

class TestDeposits:

    def test_deposit_updates_balance(self, bank, account):
        new_balance = bank.deposit("ACC001", 200.0)
        assert new_balance == 700.0
        assert account.balance == 700.0

    def test_deposit_logs_transaction(self, bank, account):
        bank.deposit("ACC001", 150.0, description="Paycheck")
        history = account.get_transaction_history()
        last = history[-1]
        assert last.transaction_type == TransactionType.DEPOSIT
        assert last.amount == 150.0
        assert last.description == "Paycheck"

    def test_deposit_balance_after_correct(self, bank, account):
        bank.deposit("ACC001", 100.0)
        history = account.get_transaction_history()
        assert history[-1].balance_after == 600.0

    def test_multiple_deposits_accumulate(self, bank, account):
        bank.deposit("ACC001", 100.0)
        bank.deposit("ACC001", 200.0)
        assert account.balance == 800.0

    def test_deposit_zero_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.deposit("ACC001", 0)

    def test_deposit_negative_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.deposit("ACC001", -50.0)

    def test_deposit_string_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.deposit("ACC001", "one hundred")

    def test_deposit_none_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.deposit("ACC001", None)

    def test_deposit_nan_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.deposit("ACC001", float("nan"))

    def test_deposit_infinity_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.deposit("ACC001", float("inf"))

    def test_deposit_on_closed_account_raises(self, bank, account):
        account.withdraw(500.0)   # drain balance so we can close
        account.close()
        with pytest.raises(AccountClosedError):
            bank.deposit("ACC001", 100.0)


# ===========================================================================
# 4. Withdrawals
# ===========================================================================

class TestWithdrawals:

    def test_withdrawal_updates_balance(self, bank, account):
        new_balance = bank.withdraw("ACC001", 200.0)
        assert new_balance == 300.0
        assert account.balance == 300.0

    def test_withdrawal_logs_transaction(self, bank, account):
        bank.withdraw("ACC001", 100.0, description="Rent")
        history = account.get_transaction_history()
        last = history[-1]
        assert last.transaction_type == TransactionType.WITHDRAWAL
        assert last.amount == 100.0
        assert last.description == "Rent"

    def test_withdrawal_exact_balance(self, bank, account):
        """Withdrawing the exact balance should succeed and leave $0."""
        new_balance = bank.withdraw("ACC001", 500.0)
        assert new_balance == 0.0

    def test_withdrawal_exceeds_balance_raises(self, bank, account):
        with pytest.raises(InsufficientFundsError):
            bank.withdraw("ACC001", 999.0)

    def test_withdrawal_zero_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.withdraw("ACC001", 0)

    def test_withdrawal_negative_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.withdraw("ACC001", -10.0)

    def test_withdrawal_nan_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.withdraw("ACC001", float("nan"))

    def test_withdrawal_infinity_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.withdraw("ACC001", math.inf)

    def test_withdrawal_on_closed_account_raises(self, bank, account):
        account.withdraw(500.0)
        account.close()
        with pytest.raises(AccountClosedError):
            bank.withdraw("ACC001", 10.0)

    def test_balance_unchanged_after_failed_withdrawal(self, bank, account):
        """Balance must not change if a withdrawal is rejected."""
        try:
            bank.withdraw("ACC001", 9999.0)
        except InsufficientFundsError:
            pass
        assert account.balance == 500.0


# ===========================================================================
# 5. Transfers
# ===========================================================================

class TestTransfers:

    def test_transfer_moves_funds(self, bank, two_accounts):
        sender, receiver = two_accounts
        bank.transfer("SEND001", "RECV001", 300.0)
        assert sender.balance   == 700.0
        assert receiver.balance == 500.0

    def test_transfer_logs_on_both_sides(self, bank, two_accounts):
        sender, receiver = two_accounts
        bank.transfer("SEND001", "RECV001", 100.0)

        sender_last   = sender.get_transaction_history()[-1]
        receiver_last = receiver.get_transaction_history()[-1]

        assert sender_last.transaction_type   == TransactionType.WITHDRAWAL
        assert receiver_last.transaction_type == TransactionType.DEPOSIT

    def test_transfer_entire_balance(self, bank, two_accounts):
        sender, receiver = two_accounts
        bank.transfer("SEND001", "RECV001", 1000.0)
        assert sender.balance == 0.0
        assert receiver.balance == 1200.0

    def test_transfer_insufficient_funds_raises(self, bank, two_accounts):
        sender, receiver = two_accounts
        with pytest.raises(InsufficientFundsError):
            bank.transfer("SEND001", "RECV001", 9999.0)

    def test_transfer_balances_unchanged_after_failure(self, bank, two_accounts):
        sender, receiver = two_accounts
        try:
            bank.transfer("SEND001", "RECV001", 9999.0)
        except InsufficientFundsError:
            pass
        assert sender.balance   == 1000.0
        assert receiver.balance == 200.0

    def test_transfer_to_self_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            bank.transfer("ACC001", "ACC001", 100.0)

    def test_transfer_from_nonexistent_raises(self, bank, two_accounts):
        with pytest.raises(AccountNotFoundError):
            bank.transfer("GHOST", "RECV001", 100.0)

    def test_transfer_to_nonexistent_raises(self, bank, two_accounts):
        with pytest.raises(AccountNotFoundError):
            bank.transfer("SEND001", "GHOST", 100.0)

    def test_transfer_from_closed_account_raises(self, bank, two_accounts):
        sender, _ = two_accounts
        sender.withdraw(1000.0)
        sender.close()
        with pytest.raises(AccountClosedError):
            bank.transfer("SEND001", "RECV001", 100.0)

    def test_transfer_to_closed_account_raises(self, bank, two_accounts):
        _, receiver = two_accounts
        receiver.withdraw(200.0)
        receiver.close()
        with pytest.raises(AccountClosedError):
            bank.transfer("SEND001", "RECV001", 100.0)

    def test_transfer_zero_raises(self, bank, two_accounts):
        with pytest.raises(InvalidAmountError):
            bank.transfer("SEND001", "RECV001", 0)

    def test_transfer_negative_raises(self, bank, two_accounts):
        with pytest.raises(InvalidAmountError):
            bank.transfer("SEND001", "RECV001", -50.0)


# ===========================================================================
# 6. Account closing
# ===========================================================================

class TestAccountClosing:

    def test_close_zero_balance_account(self, bank, account):
        account.withdraw(500.0)
        account.close()
        assert not account.is_active

    def test_close_nonzero_balance_raises(self, bank, account):
        with pytest.raises(InvalidAmountError):
            account.close()

    def test_close_already_closed_raises(self, bank, account):
        account.withdraw(500.0)
        account.close()
        with pytest.raises(AccountClosedError):
            account.close()

    def test_close_via_bank_system(self, bank):
        acc = bank.create_account("CLOSEME", "Test User", 0.0)
        bank.close_account("CLOSEME")
        assert not acc.is_active

    def test_close_nonexistent_raises(self, bank):
        with pytest.raises(AccountNotFoundError):
            bank.close_account("GHOST")


# ===========================================================================
# 7. Transaction history
# ===========================================================================

class TestTransactionHistory:

    def test_history_is_a_copy(self, bank, account):
        """Mutating the returned list must not affect the internal log."""
        history = account.get_transaction_history()
        history.clear()
        assert len(account.get_transaction_history()) == 1  # opening deposit intact

    def test_history_order_is_chronological(self, bank, account):
        bank.deposit("ACC001", 100.0)
        bank.withdraw("ACC001", 50.0)
        history = account.get_transaction_history()
        # opening deposit → deposit → withdrawal
        assert history[0].transaction_type == TransactionType.DEPOSIT
        assert history[1].transaction_type == TransactionType.DEPOSIT
        assert history[2].transaction_type == TransactionType.WITHDRAWAL

    def test_each_transaction_has_unique_id(self, bank, account):
        bank.deposit("ACC001", 10.0)
        bank.deposit("ACC001", 20.0)
        history = account.get_transaction_history()
        ids = [t.transaction_id for t in history]
        assert len(ids) == len(set(ids))

    def test_transaction_has_timestamp(self, bank, account):
        bank.deposit("ACC001", 10.0)
        history = account.get_transaction_history()
        assert history[-1].timestamp is not None

    def test_empty_history_for_zero_balance_account(self, bank):
        acc = bank.create_account("EMPTY", "Test User")
        assert acc.get_transaction_history() == []

    def test_print_transaction_history_does_not_raise(self, bank, account, capsys):
        bank.deposit("ACC001", 50.0)
        bank.withdraw("ACC001", 25.0)
        bank.print_transaction_history("ACC001")
        captured = capsys.readouterr()
        assert "ACC001" in captured.out
        assert "Eshal Waseem" in captured.out


# ===========================================================================
# 8. Floating point and precision edge cases
# ===========================================================================

class TestFloatingPointEdgeCases:

    def test_small_decimal_deposit(self, bank, account):
        """Decimal coercion should handle small float amounts correctly."""
        bank.deposit("ACC001", 0.01)
        assert round(account.balance, 2) == 500.01

    def test_repeated_small_deposits(self, bank):
        """Repeated 0.1 additions — classic float trap."""
        acc = bank.create_account("FLOAT", "Test User", 0.0)
        for _ in range(10):
            acc.deposit(0.1)
        # Decimal coercion ensures this doesn't drift to 0.9999...
        assert round(acc.balance, 10) == round(1.0, 10)

    def test_boolean_amount_rejected(self, bank, account):
        """True (==1) and False (==0) should not be accepted as amounts."""
        with pytest.raises(InvalidAmountError):
            bank.deposit("ACC001", False)
        with pytest.raises(InvalidAmountError):
            bank.deposit("ACC001", True)