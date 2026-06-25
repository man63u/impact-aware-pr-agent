from module_a import foo, foo_helper


def run():
    first = foo()  # TRUE CALLER
    second = foo_helper()  # FALSE POSITIVE TRAP
    return first, second
