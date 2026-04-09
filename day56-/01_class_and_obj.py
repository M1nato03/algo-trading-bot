class person:
    name = "unknown"
    occupation = "unknown"
    networth = "unknown" 
    def info(self):
         print(f"{self.name} is a {self.occupation} with a net worth of {self.networth}.")
    # def __init__(self,name, occupation, networth):
    #     self.name = name
    #     self.occupation = occupation
    #     self.networth = networth

# a= person("Elon Musk", "entrepreneur", "$200 billion")
a= person()
a.name = "Elon Musk"
a.occupation = "entrepreneur"
a.networth = "$200 billion"
a.info()
#print(a.name, a.occupation, a.networth) aa rite pn print kari sakay che.

#ama self atla mate chhe ke jyare 'a' jevo variable banavi tyare e self ni jagya e jai ne besi jai 

#ama je commented che e alag method chhe je constructor method chhe. 
# jyare aapde object banaviye tyare e method automatic call thai jai che.
#__init__ method ni madad thi aapde object banavta j te object ni properties set kari sakay che.