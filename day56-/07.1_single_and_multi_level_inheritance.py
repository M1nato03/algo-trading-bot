class car:
    @staticmethod
    def start():
        print("Car is starting...")

    @staticmethod   
    def stop():
        print("Car is stopping...")

class petrol_car(car):
    def color(self):
        print("The car is red")

class brand_new_car(petrol_car):
    def model(self):
        print("The car is a 2024 model")

'''my_petrol_car = petrol_car()
my_petrol_car.start()  # Inherited method from car class
my_petrol_car.color()  # Method from petrol_car class'''

my_brand_new_car = brand_new_car()
my_brand_new_car.start()  # Inherited method from car class