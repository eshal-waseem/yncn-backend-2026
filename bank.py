"""
bank.py
-------
A simplified digital banking system module.

Implements account management, deposits, withdrawals, transfers,
and transaction history with edge case handling and clean error reporting.

Author: Eshal Waseem
Date: March 24, 2026
"""

from datetime import datetime
from enum import Enum
import uuid
from decimal import Decimal, InvalidOperation


# ===========================================================================
# Enums
# ===========================================================================

class TransactionType(Enum):
    """Represents the type of a banking transaction."""
    DEPOSIT    = "DEPOSIT"
    WITHDRAWAL = "WITHDRAWAL"
    TRANSFER_IN  = "TRANSFER_IN"
    TRANSFER_OUT = "TRANSFER_OUT"


class AccountStatus(Enum):
    """Represents whether an account is active or closed."""
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"


# ===========================================================================
# Custom Exceptions
# ===========================================================================

class AccountNotFoundError(Exception):
    """Raised when an operation targets an account ID that does not exist."""
    pass


class AccountClosedError(Exception):
    """Raised when an operation is attempted on a closed account."""
    pass


class InsufficientFundsError(Exception):
    """Raised when a withdrawal or transfer exceeds the available balance."""
    pass


class InvalidAmountError(Exception):
    """Raised when a transaction amount is zero or negative."""
    pass


class AccountAlreadyExistsError(Exception):
    """Raised when attempting to create an account with a duplicate ID."""
    pass


class InvalidAccountError(Exception):
    """Raised when account metadata such as ID or owner is invalid."""
    pass


# ===========================================================================
# Transaction Class
# ===========================================================================

class Transaction:
    """
    Represents a single financial transaction on an account.

    Attributes:
        transaction_id (str): Unique identifier for the transaction.
        transaction_type (TransactionType): The type of transaction.
        amount (float): The amount involved in the transaction.
        timestamp (datetime): When the transaction occurred.
        description (str): A human-readable note about the transaction.
        balance_after (float): The account balance immediately after this transaction.
    """

    def __init__(
        self,
        transaction_type: TransactionType,
        amount: float,
        balance_after: float,
        description: str = ""
    ):
        self.transaction_id = str(uuid.uuid4())
        self.transaction_type = transaction_type
        self.amount = amount
        self.balance_after = balance_after
        self.timestamp = datetime.now()
        self.description = description

    def __repr__(self) -> str:
        return (
            f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] "
            f"{self.transaction_type.value:<15} "
            f"Amount: ${self.amount:.2f} "
            f"Balance After: ${self.balance_after:.2f}"
            + (f"  | {self.description}" if self.description else "")
        )


# ===========================================================================
# BankAccount Class
# ===========================================================================

class BankAccount:
    """
    Represents a single user bank account.

    Attributes:
        account_id (str): Unique identifier for the account.
        owner (str): Full name of the account holder.
        _balance (float): Current balance (private, accessed via property).
        _status (AccountStatus): Whether the account is ACTIVE or CLOSED.
        _transactions (list[Transaction]): Ordered log of all transactions.
    """

    def __init__(self, account_id: str, owner: str, initial_balance: float = 0.0):
        """
        Initialises a new bank account.

        Args:
            account_id (str): A unique identifier for this account.
            owner (str): The name of the account holder.
            initial_balance (float): Starting balance. Defaults to 0.0.

        Raises:
            InvalidAccountError: If account_id or owner is empty.
            InvalidAmountError: If the initial balance is negative.
        """
        if not isinstance(account_id, str) or not account_id.strip():
            raise InvalidAccountError("Account ID cannot be empty.")

        if not isinstance(owner, str) or not owner.strip():
            raise InvalidAccountError("Owner name cannot be empty.")

        validated_initial_balance = self._coerce_and_validate_amount(
            initial_balance,
            allow_zero=True,
            field_name="Initial balance"
        )

        self.account_id = account_id.strip()
        self.owner = owner.strip()
        self._balance = validated_initial_balance
        self._status = AccountStatus.ACTIVE
        self._transactions: list[Transaction] = []

        # Log the opening deposit if there is one
        if validated_initial_balance > 0:
            self._transactions.append(Transaction(
                TransactionType.DEPOSIT,
                amount=validated_initial_balance,
                balance_after=validated_initial_balance,
                description="Account opening deposit"
            ))

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def balance(self) -> float:
        """Returns the current account balance."""
        return self._balance

    @property
    def is_active(self) -> bool:
        """Returns True if the account is active."""
        return self._status == AccountStatus.ACTIVE

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _check_active(self):
        """Raises AccountClosedError if the account is not active."""
        if not self.is_active:
            raise AccountClosedError(
                f"Account '{self.account_id}' is closed and cannot process transactions."
            )

    def _coerce_and_validate_amount(
        self,
        amount,
        allow_zero: bool = False,
        field_name: str = "Transaction amount"
    ) -> float:
        """
        Normalises and validates an amount using Decimal to reduce floating
        point precision issues.

        Args:
            amount: The amount to validate.
            allow_zero (bool): Whether zero is allowed.
            field_name (str): Label used in raised error messages.

        Returns:
            float: A validated numeric amount.

        Raises:
            InvalidAmountError: If the amount is missing, invalid, negative,
            zero when not allowed, NaN, or infinite.
        """
        try:
            decimal_amount = Decimal(str(amount))
        except (InvalidOperation, ValueError, TypeError):
            raise InvalidAmountError(f"{field_name} must be a valid number. Received: {amount}")

        if not decimal_amount.is_finite():
            raise InvalidAmountError(f"{field_name} must be finite. Received: {amount}")

        if allow_zero:
            if decimal_amount < 0:
                raise InvalidAmountError(f"{field_name} cannot be negative. Received: {amount}")
        else:
            if decimal_amount <= 0:
                raise InvalidAmountError(f"{field_name} must be positive. Received: {amount}")

        return float(decimal_amount)

    def _validate_amount(self, amount: float) -> float:
        """Raises InvalidAmountError if the amount is zero or negative."""
        return self._coerce_and_validate_amount(amount, allow_zero=False)

    # ------------------------------------------------------------------
    # Core operations
    # ------------------------------------------------------------------

    def deposit(self, amount: float, description: str = "") -> float:
        """
        Credits the account by the given amount.

        Args:
            amount (float): The amount to deposit. Must be positive.
            description (str): Optional note for the transaction log.

        Returns:
            float: The updated balance after the deposit.

        Raises:
            AccountClosedError: If the account is closed.
            InvalidAmountError: If the amount is zero or negative.
        """
        self._check_active()
        amount = self._validate_amount(amount)

        self._balance += amount
        self._transactions.append(Transaction(
            TransactionType.DEPOSIT,
            amount=amount,
            balance_after=self._balance,
            description=description
        ))
        return self._balance

    def withdraw(self, amount: float, description: str = "") -> float:
        """
        Debits the account by the given amount.

        Args:
            amount (float): The amount to withdraw. Must be positive.
            description (str): Optional note for the transaction log.

        Returns:
            float: The updated balance after the withdrawal.

        Raises:
            AccountClosedError: If the account is closed.
            InvalidAmountError: If the amount is zero or negative.
            InsufficientFundsError: If the amount exceeds the current balance.
        """
        self._check_active()
        amount = self._validate_amount(amount)

        # Guard: cannot withdraw more than what is available
        if amount > self._balance:
            raise InsufficientFundsError(
                f"Insufficient funds. Requested: ${amount:.2f}, "
                f"Available: ${self._balance:.2f}"
            )

        self._balance -= amount
        self._transactions.append(Transaction(
            TransactionType.WITHDRAWAL,
            amount=amount,
            balance_after=self._balance,
            description=description
        ))
        return self._balance

    def get_transaction_history(self) -> list[Transaction]:
        """
        Returns a copy of the full transaction history for this account.

        Returns a copy so the internal log cannot be mutated externally.
        """
        return list(self._transactions)

    def close(self):
        """
        Closes the account.

        A closed account cannot process any further transactions.
        Updated rule: an account must have a zero balance before it can be closed.

        Raises:
            AccountClosedError: If the account is already closed.
            InvalidAmountError: If the account still has funds remaining.
        """
        self._check_active()

        if self._balance != 0:
            raise InvalidAmountError(
                f"Account '{self.account_id}' cannot be closed with a non-zero balance."
            )

        self._status = AccountStatus.CLOSED

    def __repr__(self) -> str:
        return (
            f"BankAccount(id='{self.account_id}', owner='{self.owner}', "
            f"balance=${self._balance:.2f}, status={self._status.value})"
        )


# ===========================================================================
# BankSystem Class
# ===========================================================================

class BankSystem:
    """
    Acts as the central registry for all accounts and orchestrates transfers.

    In a real system this would interface with a database. Here it uses
    an in-memory dictionary keyed by account_id.

    Attributes:
        _accounts (dict[str, BankAccount]): Registry of all accounts.
    """

    def __init__(self):
        self._accounts: dict[str, BankAccount] = {}

    # ------------------------------------------------------------------
    # Account management
    # ------------------------------------------------------------------

    def create_account(
        self,
        account_id: str,
        owner: str,
        initial_balance: float = 0.0
    ) -> BankAccount:
        """
        Creates and registers a new bank account.

        Args:
            account_id (str): Must be unique across the system.
            owner (str): Name of the account holder.
            initial_balance (float): Optional opening balance.

        Returns:
            BankAccount: The newly created account.

        Raises:
            AccountAlreadyExistsError: If the account_id is already in use.
            InvalidAccountError: If account_id or owner is invalid.
            InvalidAmountError: If the initial balance is negative.
        """
        if not isinstance(account_id, str) or not account_id.strip():
            raise InvalidAccountError("Account ID cannot be empty.")

        normalised_account_id = account_id.strip()

        if normalised_account_id in self._accounts:
            raise AccountAlreadyExistsError(
                f"An account with ID '{normalised_account_id}' already exists."
            )

        account = BankAccount(normalised_account_id, owner, initial_balance)
        self._accounts[normalised_account_id] = account
        return account

    def get_account(self, account_id: str) -> BankAccount:
        """
        Retrieves an account by its ID.

        Args:
            account_id (str): The unique account identifier.

        Returns:
            BankAccount: The matching account object.

        Raises:
            AccountNotFoundError: If no account with that ID exists.
        """
        if account_id not in self._accounts:
            raise AccountNotFoundError(
                f"No account found with ID '{account_id}'."
            )
        return self._accounts[account_id]

    def get_balance(self, account_id: str) -> float:
        """
        Returns the current balance of an account.

        Args:
            account_id (str): The unique account identifier.

        Returns:
            float: Current balance.
        """
        return self.get_account(account_id).balance

    def close_account(self, account_id: str):
        """
        Closes an account by ID.

        Args:
            account_id (str): The unique account identifier.

        Raises:
            AccountNotFoundError: If the account does not exist.
            AccountClosedError: If the account is already closed.
            InvalidAmountError: If the account still has a non-zero balance.
        """
        self.get_account(account_id).close()

    # ------------------------------------------------------------------
    # Transactions
    # ------------------------------------------------------------------

    def deposit(self, account_id: str, amount: float, description: str = "") -> float:
        """Deposits funds into the specified account."""
        return self.get_account(account_id).deposit(amount, description)

    def withdraw(self, account_id: str, amount: float, description: str = "") -> float:
        """Withdraws funds from the specified account."""
        return self.get_account(account_id).withdraw(amount, description)

    def transfer(
        self,
        from_account_id: str,
        to_account_id: str,
        amount: float,
        description: str = ""
    ):
        """
        Transfers funds between two accounts atomically.

        The debit happens first. If the credit fails for any reason,
        the debit is rolled back to keep the system consistent.

        Args:
            from_account_id (str): Account to debit.
            to_account_id (str): Account to credit.
            amount (float): Amount to transfer. Must be positive.

        Raises:
            AccountNotFoundError: If either account does not exist.
            AccountClosedError: If either account is closed.
            InsufficientFundsError: If the source account lacks funds.
            InvalidAmountError: If the amount is zero or negative.
        """
        if from_account_id == to_account_id:
            raise InvalidAmountError("Cannot transfer funds to the same account.")

        sender = self.get_account(from_account_id)
        receiver = self.get_account(to_account_id)

        # Validate both accounts are active before touching any balance
        sender._check_active()
        receiver._check_active()

        amount = sender._validate_amount(amount)

        note = description or f"Transfer to {to_account_id}"

        # Debit sender first
        sender.withdraw(amount, description=note)

        # Credit receiver — if this raises, roll back the debit
        try:
            receiver.deposit(amount, description=f"Transfer from '{from_account_id}'")
        except Exception as e:
            # Rollback: re-credit the sender to restore original state
            try:
                sender.deposit(amount, description="Rollback: transfer failed")
            except Exception as rollback_error:
                raise RuntimeError(
                    "Transfer failed during credit phase, and rollback also failed. "
                    f"System may be inconsistent. Credit error: {e}; Rollback error: {rollback_error}"
                )
            raise RuntimeError(
                f"Transfer failed during credit phase and was rolled back. Reason: {e}"
            )

    def get_transaction_history(self, account_id: str) -> list[Transaction]:
        """Returns the full transaction history for the specified account."""
        return self.get_account(account_id).get_transaction_history()

    def print_transaction_history(self, account_id: str):
        """Prints a formatted transaction history for the specified account."""
        account = self.get_account(account_id)
        history = account.get_transaction_history()

        print(f"\nTransaction History — {account.owner} ({account_id})")
        print("=" * 70)
        if not history:
            print("  No transactions on record.")
        for txn in history:
            print(f"  {txn}")
        print("=" * 70)
        print(f"  Current Balance: ${account.balance:.2f}\n")