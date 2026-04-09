class A:
    print("This is class A")

class B:
    print("This is class B")

class C(A, B):
    print("This is class C")

c1 = C()
#result:- 
# This is class A,
# This is class B,
# This is class C