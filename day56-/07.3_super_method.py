class car:
    
    def __init__(self,type):
        self._type = type
    
    @staticmethod
    def start():
        print("Car is starting...")

    
    @staticmethod
    def stop():
        print("Car is stopping... ")

class toyota_car(car):

    def __init__(self, type, name):
        super().__init__(type)
        self._name = name 

car1 = toyota_car("petrol", "supra mk 4")
print(f"Car type: {car1._type}, Name: {car1._name}")

# toh ama apde super method no use kariye che to parent class ni properties ne access kari sakiye che.
# aa super method tyare use thai jyare apde child class ma parent class ni 
# properties ne access karvi hoy je inheritance ma aavi hoi.
 
