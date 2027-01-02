"""utils.py
============

A few utility functions for this project.
"""

from typing import final
import linecache
import os
import sys
import uuid

import token_utils  # to find the path of site-packages
import tokenize as py_tokenize
from io import StringIO

PYTHON = os.path.dirname(os.__file__)
SITE_PACKAGES = os.path.dirname(token_utils.__file__)
IDEAS = os.path.dirname(__file__)
TESTS = os.path.normpath(os.path.join(IDEAS, "../..", "tests"))
HOME = os.path.expanduser("~")


# The following is used in other files; to be used when
# None would not be a valid choice
@final
class DEFAULT:
    pass


def register_modified_source(filename: str, modified_source: str):
    """Register modified source for proper traceback display"""
    # When we modify the source by adding lines,
    # traceback might display the wrong error lines since they
    # retrieve the unmodified source from the disk.
    # This is meant to correct this.
    lines = [line + "\n" for line in modified_source.splitlines()]
    # Format: (size, mtime, lines, fullname)
    # Setting mtime to None prevents linecache from invalidating it against disk
    linecache.cache[filename] = (
        len(modified_source),
        None,
        lines,
        filename,
    )


def shorten_path(path):
    """Utility function used to reduce the length of the path shown
    to a user, including removing the extension.
    For example, a path for a module in the Python
    standard library might be shown as::

        PYTHON:/module

    whereas a file found in the user's root directory might be shown
    as::

         ~/file
    """
    # On Windows, the filenames are not case-sensitive
    # and the way Python displays filenames may vary.
    # To properly compare, we convert everything to lowercase
    # However, we ensure that the shortened path retains its cases
    # ext = os.path.splitext(path)[1]

    path_lower = path.lower()
    # path_lower = os.path.splitext(path_lower)[0]

    if path_lower.startswith(PYTHON.lower()) and path_lower != PYTHON.lower():
        path = "PYTHON:" + path[len(PYTHON) :]
    elif path_lower.startswith(IDEAS.lower()) and path_lower != IDEAS.lower():
        path = "IDEAS:" + path[len(IDEAS) :]
    elif path_lower.startswith(TESTS.lower()) and path_lower != TESTS.lower():
        path = "TESTS:" + path[len(TESTS) :]
    elif (
        path_lower.startswith(SITE_PACKAGES.lower())
        and path_lower != SITE_PACKAGES.lower()
    ):
        path = "SITE-PACKAGES:" + path[len(SITE_PACKAGES) :]
    elif path_lower.startswith(HOME.lower()):
        path = "~" + path[len(HOME) :]
    # convert \\ to / to avoid problem when copy-pasting in docs
    # remove my home directory if it's in my local copy of ideas repo
    return path.replace("\\", "/").replace("~/github/ideas/", "")


def print_paths():
    """Prints the values of the path abbreviations used in shorten_path()."""
    print(f"~: {HOME}")
    print(f"PYTHON: {PYTHON}")
    print(f"IDEAS: {IDEAS}")
    print(f"SITE-PACKAGES {SITE_PACKAGES}")
    if os.path.exists(TESTS):
        print(f"TESTS: {TESTS}")


def generate_variable_names():
    """Generator that yields random variable names"""
    while True:
        name = uuid.uuid4()
        yield f"_{name.hex}"


def generate_predictable_names():
    """Generator that yields predictable variable names - useful for testing.

    The names are of the form _N where N is an integer, starting at 1,
    and incrementing by 1 for each subsequent name.
    """
    index = 0
    while True:
        index += 1
        yield f"_{index}"


class ReadOnly:
    """
    This class is used to make a module immutable (read-only),
    preventing any change to its content. Use it as follows:

    read_only_module = ReadOnly(module)
    """

    # Usually, one would write "module = ReadOnly(module)"

    def __init__(self, module):
        self.__dict__["_private_dict"] = module
        self.__dict__.update(module.__dict__)

    @property
    def _private_dict(self):
        return None

    def __getattr__(self, name):
        return getattr(self._private_dict, name)

    def __setattr__(self, name, value):
        raise AttributeError(f"You cannot change the value of {self.__name__}.{name}.")

    def __delattr__(self, name):
        raise AttributeError(f"You cannot delete {self.__name__}.{name}.")


def freeze_globally(module_name):
    """Imports a module, transforms it into a ReadOnly version,
    and replaces the existing module in sys.modules[module_name]
    by this frozen version so that any subsequent import will be
    the frozen module.

    This is used to freeze various modules including built-in ones
    (like math) which our import hooks cannot import and modify.
    """
    module = __import__(module_name)
    frozen_module = ReadOnly(module)
    sys.modules[module_name] = frozen_module  # type: ignore
    return frozen_module


def get_significant_tokens(source):  # adapted from friendly-traceback
    """Gets a list of tokens from a source (str), ignoring comments
    as well as any token whose string value is either null or
    consists of spaces, newline or tab characters.

    If an exception is raised by Python's tokenize module, the list of tokens
    accumulated up to that point is returned.
    """
    for tok in py_tokenize.generate_tokens(StringIO(source).readline):
        token = token_utils.Token(tok)
        if not token.string.strip():
            continue
        if token.is_comment():
            continue
        yield token


# The following is used to avoid circular imports (during tests?) when
# we have hooks that insert code making use of stdlib modules such as
#    from fractions import Fraction
if hasattr(sys, "stdlib_module_names"):  # Python 3.10+
    std_lib_names = sys.stdlib_module_names  # type: ignore[import]
else:
    std_lib_names = {
        "abc",
        "aifc",
        "antigravity",
        "argparse",
        "array",
        "ast",
        "asynchat",
        "asyncio",
        "asyncore",
        "atexit",
        "audioop",
        "base64",
        "bdb",
        "binascii",
        "binhex",
        "bisect",
        "builtins",
        "bz2",
        "cProfile",
        "calendar",
        "cgi",
        "cgitb",
        "chunk",
        "cmath",
        "cmd",
        "code",
        "codecs",
        "codeop",
        "collections",
        "colorsys",
        "compileall",
        "concurrent",
        "configparser",
        "contextlib",
        "contextvars",
        "copy",
        "copyreg",
        "crypt",
        "csv",
        "ctypes",
        "curses",
        "dataclasses",
        "datetime",
        "dbm",
        "decimal",
        "difflib",
        "dis",
        "distutils",
        "doctest",
        "email",
        "encodings",
        "ensurepip",
        "enum",
        "errno",
        "faulthandler",
        "fcntl",
        "filecmp",
        "fileinput",
        "fnmatch",
        "formatter",
        "fpectl",
        "fractions",
        "ftplib",
        "functools",
        "gc",
        "genericpath",
        "getopt",
        "getpass",
        "gettext",
        "glob",
        "graphlib",
        "grp",
        "gzip",
        "hashlib",
        "heapq",
        "hmac",
        "html",
        "http",
        "idlelib",
        "imaplib",
        "imghdr",
        "imp",
        "importlib",
        "inspect",
        "io",
        "ipaddress",
        "itertools",
        "json",
        "keyword",
        "lib2to3",
        "linecache",
        "locale",
        "logging",
        "lzma",
        "macpath",
        "macurl2path",
        "mailbox",
        "mailcap",
        "marshal",
        "math",
        "mimetypes",
        "mmap",
        "modulefinder",
        "msilib",
        "msvcrt",
        "multiprocessing",
        "netrc",
        "nis",
        "nntplib",
        "ntpath",
        "nturl2path",
        "numbers",
        "opcode",
        "operator",
        "optparse",
        "os",
        "ossaudiodev",
        "parser",
        "pathlib",
        "pdb",
        "pickle",
        "pickletools",
        "pipes",
        "pkgutil",
        "platform",
        "plistlib",
        "poplib",
        "posix",
        "posixpath",
        "pprint",
        "profile",
        "pstats",
        "pty",
        "pwd",
        "py_compile",
        "pyclbr",
        "pydoc",
        "pydoc_data",
        "pyexpat",
        "queue",
        "quopri",
        "random",
        "re",
        "readline",
        "reprlib",
        "resource",
        "rlcompleter",
        "runpy",
        "sched",
        "secrets",
        "select",
        "selectors",
        "shelve",
        "shlex",
        "shutil",
        "signal",
        "site",
        "smtpd",
        "smtplib",
        "sndhdr",
        "socket",
        "socketserver",
        "spwd",
        "sqlite3",
        "sre_compile",
        "sre_constants",
        "sre_parse",
        "ssl",
        "stat",
        "statistics",
        "string",
        "stringprep",
        "struct",
        "subprocess",
        "sunau",
        "symbol",
        "symtable",
        "sys",
        "sysconfig",
        "syslog",
        "tabnanny",
        "tarfile",
        "telnetlib",
        "tempfile",
        "termios",
        "textwrap",
        "this",
        "threading",
        "time",
        "timeit",
        "tkinter",
        "token",
        "tokenize",
        "trace",
        "traceback",
        "tracemalloc",
        "tty",
        "turtle",
        "turtledemo",
        "types",
        "typing",
        "unicodedata",
        "unittest",
        "urllib",
        "uu",
        "uuid",
        "venv",
        "warnings",
        "wave",
        "weakref",
        "webbrowser",
        "winreg",
        "winsound",
        "wsgiref",
        "xdrlib",
        "xml",
        "xmlrpc",
        "xxlimited",
        "xxsubtype",
        "zipapp",
        "zipfile",
        "zipimport",
        "zlib",
        "zoneinfo",
    }
