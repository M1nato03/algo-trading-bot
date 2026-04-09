def greet(fx):
    def mfx(*args, **kwargs):
        print("Hello, welcome to the world of decorators!")
        fx(*args, **kwargs)
        print("Goodbye, see you next time!")
    return mfx

@greet
def my_function():
    print("This is my function.")
@greet
def add(a, b):
    return a + b

#greet(my_function)() same as @greet
my_function()
add(5, 3)
#aa decorator function ek function lye ane ene edit kre ane return kre. 
# Aapde greet function ma mfx function banaviye che je my_function ne call kare che 
# ane pehla ane pachi message print kare che.

# *args:-“Give me however many values you want, I’ll collect them in a tuple.”
# **kwargs:-“Give me however many keyvalue/keywords pairs you want, I’ll collect them in a dictionary.”
        #aa type nu kaam hoi aa bey nu

'''def example(a, b, *args, **kwargs):
    print("a =", a)
    print("b =", b)
    print("args =", args)
    print("kwargs =", kwargs)

example(1, 2, 3, 4, x=10, y=20)

a = 1
b = 2
args = (3, 4)
kwargs = {'x': 10, 'y': 20}
avo answer avse '''

# avi rite normal parameter ni sathe pn use kri sakay che.

'''class person:
    def __init__(self, name, age):
        self.name = name
        self.age = age
    @staticmethod
    def hello():
        print("Hello, welcome to the world of static methods!")
        
    
a=person("Alice", 30)
a.hello()

Hello, welcome to the world of static methods!

avi rite function ma self no lakhvu hoi to @staticmethod lakhi ne decorator banai sakay che.'''