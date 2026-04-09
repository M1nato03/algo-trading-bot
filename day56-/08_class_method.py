'''
class person:
    name = "unknown"

    def change_name(self, new_name):
        self.name = new_name

p1 = person()
print(person.name)  # Output: unknown
p1.change_name("Alice")
print(p1.name)  # Output: Alice
'''   
class person:
    name = "unknown"

    @classmethod
    def change_name(cls, new_name):
        cls.name = new_name
        # 1.person.name = new_name  # This will also change the class attribute

    # 2.def change_name(self, new_name):
          # self.__class__ = new_name 
    # aa bey method ne use krine pn je output unknown avtu tu ene change krine navu name aapi sakiye che.
    # @classmethod nu pn same j type nu kaam hoi 