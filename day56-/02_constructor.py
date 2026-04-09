class person:
    def __init__(self, name, age):
        self.name = name
        self.age = age
    # def __init__(self): (default constructor)
    #     print("This is the constructor method.")

    def display(self):
        print(f"Name: {self.name}, Age: {self.age}")

a = person("Alice", 30)
b= person("Bob", 25)
a.display()
b.display()