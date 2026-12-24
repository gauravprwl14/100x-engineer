# expect: pass
# The same page with its names defined as cards: a heading that is the name, the meaning below.
bash "$(dirname "${BASH_SOURCE[0]}")/good.sh"
python3 - <<'PY'
import re
from pathlib import Path
page = Path("explainer.html")
cards = ("<h3>Gatehouse</h3><p>Our checkout: it accepts or refuses each order.</p>"
         "<h3>Shadow ledger</h3><p>A saved copy of the stock counts.</p>"
         "<h3>Tally run</h3><p>The job that rewrites that copy every 15 minutes.</p>")
page.write_text(re.sub(r"<ul>.*</ul>", lambda _: cards, page.read_text(), flags=re.S))
PY
