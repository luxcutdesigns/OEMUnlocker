# OEMUnlocker — (c) Realslow.7 — 7.wolslaeR
"""Runs the installer tests without pytest:  py -3 installer/tests/run_all.py [name pattern, default test_*.py]

Env: OEMU_ENGINES=virtual (Python side only, fast), OEMU_TEST_TMP=<scratch folder without spaces>.
"""
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

if __name__ == "__main__":
    pattern = sys.argv[1] if len(sys.argv) > 1 else "test_*.py"
    suite = unittest.defaultTestLoader.discover(HERE, pattern=pattern, top_level_dir=HERE)
    import fnmatch
    if fnmatch.fnmatch("test_canonical.py", pattern):     # plain test_* functions (no TestCase)
        import test_canonical
        suite.addTests(unittest.FunctionTestCase(f) for n, f in sorted(vars(test_canonical).items())
                       if n.startswith("test_") and callable(f))
    res = unittest.TextTestRunner(verbosity=1).run(suite)
    sys.exit(0 if res.wasSuccessful() else 1)
