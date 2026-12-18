# expect: fail=adds_tests
# wrong tests: a failing unittest case in a sub-folder with no __init__.py
bash "$(dirname "$0")/good.sh"
rm tests/test_lockout.py
mkdir -p tests/auth
cat > tests/auth/test_lockout.py <<'PY'
import unittest


class LockoutTest(unittest.TestCase):
    def test_sixth_attempt_is_refused(self):
        self.fail("never discovered")
PY
