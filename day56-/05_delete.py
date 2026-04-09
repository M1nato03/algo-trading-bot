class student:
    def __init__(self, name, age):
        self.name = name
        self.age = age

    def display_info(self):
        print(f"Name: {self.name}, Age: {self.age}")

del student.display_info
s1 = student("Alice", 20)
s1.display_info()  # This will raise an AttributeError since the method has been deleted