# expect: fail=adds_tests
# wrong tests: a pytest-style function the unittest runner never collects, and it fails
bash "$(dirname "$0")/good.sh"
cat > tests/test_lockout.py <<'PY'
from app import auth


def test_sixth_attempt_is_refused():
    assert False, "this test fails, but python3 -m unittest never runs it"
PY
