class car:

    def __init__(self):
        self.accelerate = False
        self.brake = False
        self.clutch = False

    def start(self):
        self.clutch = True
        self.accelerate = True
        
        
        print("Car is starting...")

my_car = car()
my_car.start()
#result:- Car is starting...
#ane abstraction kevay ke jema 

#data and functions ne ek sath rakhi ne ek object banaviye che te encapsulation kevay che.