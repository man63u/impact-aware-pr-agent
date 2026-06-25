"""Module docs mention foo."""  # FALSE POSITIVE TRAP

from module_a import foo

NOTE = "foo appears in a normal string"  # FALSE POSITIVE TRAP


def run():
    # remember to call foo before X  # FALSE POSITIVE TRAP
    return foo()  # TRUE CALLER
