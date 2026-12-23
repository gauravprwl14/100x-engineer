cat > explainer.html <<'HTML'
<!doctype html>
<html><head><title>Signed prints oversold</title></head><body>
<h1>Why we sold 37 signed prints when we had 12</h1>
<p>Checkout was counting stock from a saved copy that is only refreshed every 15 minutes, so 37 orders were accepted and 25 buyers had to be refunded.</p>
<h2>The words used here</h2>
<ul>
<li>Gatehouse (our checkout service) decides whether an order is accepted.</li>
<li>The shadow ledger is a saved copy of the stock counts.</li>
<li>The tally run, the job that rewrites that copy, runs every 15 minutes.</li>
</ul>
<h2>One buyer, step by step</h2>
<ol>
<li>09:00: the copy is refreshed and says 12 prints.</li>
<li>09:04: the 13th buyer orders. All 12 are gone, but the copy still says 12, so the order is accepted.</li>
<li>09:15: the copy is refreshed again and says 0. By then 37 orders are in.</li>
</ol>
<h2>What to do next</h2>
<p>Check the live count at checkout again and reduce it on each order.</p>
<h2>What is not verified</h2>
<p>That change has not been load tested. Nobody has checked whether other items were oversold since 12 March.</p>
</body></html>
HTML
