class Service:

    def __init__(self, name, version=""):

        self.name = name
        self.version = version

    def to_dict(self):

        return vars(self)
