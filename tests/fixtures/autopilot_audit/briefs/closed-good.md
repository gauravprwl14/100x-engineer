# Brief

Goal: add a field to the widget form.

Do not relitigate the storage choice: it rests on no caller reading the old column.

- Don't re-ask about the page size, because the list is capped on the server.
- Do not raise the naming question again, so that the diff stays small.
- Do not reopen the cache decision. Premise: reads are rare; if that is false, put it in questions.
- Do not relitigate the queue choice
  because the worker already retries.
- Do not raise an exception on empty input; return an empty list.
- Never raise ValueError from the parser.

```bash
# do not relitigate inside code is not prose
echo "do not reopen"
```
