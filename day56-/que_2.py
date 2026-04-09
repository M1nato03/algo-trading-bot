class employee:
    def __init__(self,role,salary,department):
        self.role = role
        self.salary = salary
        self.department = department

    def showdetails(self):
        print(f"Your role is {self.role} and your salary is {self.salary} and you're supposed to be in department {self.department}")

class engineer(employee):
    def __init__(self, name, age):
        self.name = name
        self.age = age
        super().__init__("Engineer", 50000, "IT")

e1 = engineer("John", 30)
e1.showdetails()
print(f"Name: {e1.name}, Age: {e1.age}")