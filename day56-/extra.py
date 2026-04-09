class student:
    def __init__(self, marks_physics, marks_chemistry, marks_math):
        self.markp = marks_physics
        self.markc = marks_chemistry
        self.markm = marks_math

    def avg(self):
        return (self.markp + self.markc + self.markm) / 3
    
s1 = student(85, 90, 80)
print(s1.avg())