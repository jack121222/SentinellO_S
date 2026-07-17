class Port:

    def __init__(self, number, protocol, state, service):

        self.number = number
        self.protocol = protocol
        self.state = state
        self.service = service

    def to_dict(self):

        return vars(self)
