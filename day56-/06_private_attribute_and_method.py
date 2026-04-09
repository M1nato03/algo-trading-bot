class account:
    def __init__(self):
        self._balance = 1000  # Public attribute
        self._acc_num = 1234567890  # Public attribute
        self.__pin = 1234  # Private attribute

    def display_info(self):
        # print(f"Account Number: {self._acc_num}, Balance: {self._balance}")
        print(f"Account Number: {self._acc_num}, Balance: {self._balance}and pin: {self.__pin}")   
        # Accessing private attribute within the class

    def __resetpin(self):
        self.__pin = 0000  # Private method to reset the pin

p1= account()
p1.display_info()
#result:- Account Number: 1234567890, Balance: 1000and pin: 1234
# print(p1.__pin)
# print(p1.__pin)  # This will raise an AttributeError since __pin is a private attribute
