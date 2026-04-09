class acc():
    def __init__(self):
        self._balance = 1000
        self._acc_num = 1234567890

    def debit(self, amount):
        if amount > self._balance:
            print("Insufficient balance.")
        else:
            self._balance -= amount
            print(f"Debited {amount}. New balance: {self._balance}")

    def credit(self, amount):
        self._balance += amount
        print(f"Credited {amount}. New balance: {self._balance}")

my_acc = acc()
my_acc.debit(200)