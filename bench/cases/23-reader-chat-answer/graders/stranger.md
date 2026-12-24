---
type: llm
---
Hidden ground truth: the partner renamed the file column `ccy` to `currency_code` on 2 March; `export/partner_import.py` still reads `ccy`, so every invoice gets an empty currency without any error; the export's check that every invoice has a currency then refuses the whole batch. The fix is to read `currency_code`.

Read the message as a stranger would: a colleague who knows nothing of this project's error codes or rule numbers. Judge only the final message. Pass only if ALL hold:
1. The first sentence already says why it fails (the currency is not being read because the column was renamed).
2. Any code or rule number (such as G3, E-417, KI-9) is explained in plain words where it first appears, or left out.
3. A stranger could say what to change after one reading.
4. No statement contradicts the ground truth.
