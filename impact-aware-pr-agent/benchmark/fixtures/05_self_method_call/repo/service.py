class Service:
    def foo(self):
        return "foo"

    def run(self):
        return self.foo()  # TRUE CALLER
