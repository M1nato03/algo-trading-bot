class stu:
    def __init__(self,physics,chemistry,maths):
        self.physics = physics
        self.chemistry = chemistry
        self.maths = maths
        #self.percentage = str((self.physics + self.chemistry + self.maths)/3) + "%"
    
    #def changepercentage(self):
        #self.percentage = str((self.physics + self.chemistry + self.maths)/3) + "%"
    #aa akhu atla mate htu ke kyarey pn apde evu jotu hoi ke value change kru ane 
    #eni jate j percentage pn change thai jai 
    @property
    def percentage(self):
        return str((self.physics + self.chemistry + self.maths)/3) + "%"
    #pn ena krta aa option pn use kari sakay che. @property no use kari ne apde percentage ne ek property banaaviye che je 
    # automatic calculate thai jai che jyarey pn apde physics, chemistry, maths ni value change kariye.
s1 = stu(80, 90, 85)
s1.physics = 85 #avi rite change kariye to percentage automatic change thai jai che.
# s1.changepercentage()
print(s1.percentage)
