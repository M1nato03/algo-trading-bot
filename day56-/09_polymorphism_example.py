class complex:
    def __init__(self,real,img):
        self.real = real
        self.img = img

    def display(self):
        print(f"{self.real} + {self.img}i")
#additon of two complex numbers
    def __add__(self,num2):
        real_sum = self.real + num2.real
        img_sum = self.img + num2.img
        return complex(real_sum, img_sum)
#subtraction of two complex numbers
    def __sub__(self,num2):
        real_sub = self.real - num2.real
        img_sub = self.img - num2.img
        return complex(real_sub, img_sub)
#avi j irte multiplication, division, etc. ni method pan banaavi sakay che.
#__add__, __sub__, __mul__, __truediv__, etc jeva function ne dunder function kevay che. 
# aa function ne override kari ne apde complex class ma addition, subtraction, multiplication, division ni 
# functionality add kari sakay che.

c1 = complex(2,3)
c1.display()  # Output: 2 + 3i

c2 = complex(4,5)
c2.display()  # Output: 4 + 

c3 = c1+c2
c3.display()  # Output: 6 + 8i