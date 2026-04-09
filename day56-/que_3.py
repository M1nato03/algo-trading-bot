class order:
    def __init__(self, item, price):
        self.item = item
        self.price = price

    def __gt__(self, item2):
            return self.price > item2.price
#alternate bit more complex way to do it but better
        # price1 = self.price
        # price2 = item2.price
        # if price1 > price2:
        #     print(f"{self.item} > {item2.item}")
        #     return True
        # else:
        #     print(f"{self.item} <= {item2.item}")
        #     return False

o1= order("Laptop", 1000)
o2= order("Phone", 500)
print(o1 > o2)  # This will call the __gt__ method and return True since 1000 > 500