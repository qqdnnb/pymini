"""面向对象 + 异常。"""
class InsufficientFunds(Exception):
    pass


class Account:
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("must be positive")
        self.balance += amount
        return self.balance

    def withdraw(self, amount):
        if amount > self.balance:
            raise InsufficientFunds("not enough")
        self.balance -= amount
        return self.balance

    def __repr__(self):
        return f"Account({self.owner!r}, {self.balance})"


account = Account("ann", 100)
print(account, account.deposit(50), account.withdraw(30))
try:
    account.withdraw(1000)
except InsufficientFunds as err:
    print("blocked:", err)
print(account)
