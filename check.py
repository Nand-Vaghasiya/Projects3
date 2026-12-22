"""Isolate demo databases even when imported app modules initialize local state."""

import os
import tempfile
import unittest

if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as td:
        os.environ["WORK_HOME"] = td
        suite = unittest.defaultTestLoader.discover("tests")
        if not suite.countTestCases():
            raise SystemExit("No tests discovered")
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        raise SystemExit(not result.wasSuccessful())
