class Host:

    def __init__(self, ip, hostname="", state="unknown"):

        self.ip = ip
        self.hostname = hostname
        self.state = state

    def to_dict(self):

        return vars(self)
