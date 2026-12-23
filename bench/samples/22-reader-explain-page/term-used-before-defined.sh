# expect: fail=jargon_explained_at_first_use
# A heading, then a sentence that uses the name without saying what it is.
bash "$(dirname "${BASH_SOURCE[0]}")/good.sh"
python3 - <<'PY'
from pathlib import Path
page = Path("explainer.html")
page.write_text(page.read_text().replace("<h2>The words used here</h2>",
    "<h2>What Gatehouse saw</h2><p>Gatehouse accepted every order.</p>"))
PY
