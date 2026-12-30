"""Settings and messages of the code standards scan (tests/standards)."""

from agent.constants.base import ConstantNamespace


class StandardsScope(ConstantNamespace):
    """Which files the code standards scan reads, and which packages may hold string literals."""

    SOURCE_DIRS = ("agent", "tools", "tests")
    ROOT_FILES = ("main.py",)
    PYTHON_GLOB = "*.py"
    SKIPPED_PARTS = frozenset({".venv", "__pycache__", ".git"})
    CONSTANT_PACKAGES = (("agent", "constants"), ("tests", "constants"))
    BYTE_ORDER_MARK = b"\xef\xbb\xbf"
    SOURCE_ENCODING = "utf-8-sig"
    PATH_SEPARATOR = "/"
    # No source file may reach this many lines.
    MAX_FILE_LINES = 600
    # The agent itself; code only the tests need belongs in tests/.
    PRODUCT_ROOTS = frozenset({"agent", "tools", "main.py"})
    ENUM_BASES = frozenset({"Enum", "StrEnum", "IntEnum"})
    DATACLASS = "dataclass"
    DUNDER = "__"
    # Methods and settings Python's own HTTP server looks up by name.
    CALLED_BY_LIBRARIES = frozenset({"do_GET", "log_message", "timeout"})


class StandardsText(ConstantNamespace):
    """What the standards scan reports for each broken rule."""

    NO_FILES = "the scan found no Python files"
    TOO_LONG = "{} has {} lines; every file must stay under {}"
    MODULE_FUNCTION = "{}:{} function {} is defined at module level; put it in a class"
    MODULE_LAMBDA = "{}:{} lambda is assigned at module level; put it in a class"
    STRING_LITERAL = "{}:{} string literal outside the constants packages"
    F_STRING = "{}:{} f-string outside the constants packages"
    CLASS_DOCSTRING = "{}:{} class {} has no docstring saying what it is for"
    MODULE_DOCSTRING = "{} has no module docstring"
    BYTE_ORDER_MARK = "{} starts with a byte order mark"
    UNUSED = "{}:{} {} is used nowhere in the agent; use it or remove it"


class StandardsSample(ConstantNamespace):
    """Small made-up modules the scan must flag (or pass), to prove the scan itself works."""

    PARTS = ("agent", "sample.py")
    CONSTANTS_PARTS = ("agent", "constants", "sample.py")
    TEST_CONSTANTS_PARTS = ("tests", "constants", "sample.py")
    CLEAN = (
        '"""Doc."""\n\n\nclass Fine:\n    """Doc."""\n\n'
        "    def run(self) -> int:\n        \"\"\"Doc.\"\"\"\n        return 1\n"
    )
    LOOSE_FUNCTION = '"""Doc."""\n\n\ndef loose():\n    return None\n'
    LOOSE_ASYNC_FUNCTION = '"""Doc."""\n\n\nasync def loose():\n    return None\n'
    LOOSE_LAMBDA = '"""Doc."""\n\nloose = lambda: None\n'
    STRING = '"""Doc."""\n\nNAME = "x"\n'
    SINGLE_QUOTED = "\"\"\"Doc.\"\"\"\n\nNAME = 'x'\n"
    F_STRING = '"""Doc."""\n\nNAME = f"{1} and {2}"\n'
    BYTES = '"""Doc."""\n\nNAME = b"x"\n'
    CLASS_WITHOUT_DOCSTRING = '"""Doc."""\n\n\nclass Bare:\n    VALUE = 1\n'
    NO_MODULE_DOCSTRING = 'class Fine:\n    """Doc."""\n'
    DOCSTRING_HEAD = '"""Doc."""\n'
    UNUSED_CLASS = '"""Doc."""\n\n\nclass Idle:\n    """Doc."""\n'
    UNUSED_METHOD = CLEAN + "\n\nFine\n"
    UNUSED_CONSTANT = '"""Doc."""\n\n\nclass Fine:\n    """Doc."""\n\n    SIZE = 1\n\n\nFine\n'
    REGISTERED_CLASS = '"""Doc."""\n\n\n@Registry.register\nclass Handler:\n    """Doc."""\n'
    ENUM_CLASS = '"""Doc."""\n\n\nclass Kind(StrEnum):\n    """Doc."""\n\n    FIRST = "a"\n\n\nKind\n'
    EVERYTHING_USED = CLEAN + "\n\nFine().run()\n"
    IMPORT_ONLY = '"""Doc."""\n\nfrom agent.sample import Idle\n'
    USED_BY_TEST = '"""Doc."""\n\nIdle\n'
    OTHER_PARTS = ("agent", "other.py")
    TEST_PARTS = ("tests", "sample.py")
    FILLER_LINE = "VALUE = 1\n"
