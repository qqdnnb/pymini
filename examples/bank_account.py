"""小型业务模拟：类、异常与属性。"""


class InsufficientFunds(Exception):
    pass


class Account:
    def __init__(self, owner, balance=0):
        self.owner = owner
        self.balance = balance
        self.history = []

    def deposit(self, amount):
        if amount <= 0:
            raise ValueError("存款必须为正数")
        self.balance += amount
        self.history.append(("存入", amount))
        return self.balance

    def withdraw(self, amount):
        if amount > self.balance:
            raise InsufficientFunds("余额不足")
        self.balance -= amount
        self.history.append(("取出", amount))
        return self.balance

    def __repr__(self):
        return f"Account({self.owner!r}, 余额={self.balance})"


account = Account("小明", 100)
print(account)
account.deposit(50)
print(account.withdraw(30))
print(account)

try:
    account.withdraw(1000)
except InsufficientFunds as err:
    print("失败：", err)

try:
    account.deposit(-5)
except ValueError as err:
    print("失败：", err)

print(account.history)
print(account.balance)
