def foo():
    return "unrelated"


def unrelated_caller():
    return foo()  # FALSE POSITIVE TRAP
