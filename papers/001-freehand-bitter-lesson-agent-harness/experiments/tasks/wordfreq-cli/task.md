Write a command-line tool `/workspace/wordfreq.py` (Python standard library only).

Usage: `python wordfreq.py FILE [--top N] [--min-len L] [--ignore-case] [--json]`

- A word is a maximal run of letters A-Z/a-z (anything else separates words).
- Count occurrences of each word with length >= L (default 1).
- With `--ignore-case`, words are compared and reported in lower case; otherwise case-sensitive.
- Output the N most frequent words (default 10), sorted by count descending, ties broken alphabetically
  (plain string order).
- Default output: one line per word, `word<TAB>count`.
- With `--json`: a single JSON list of `[word, count]` pairs.
- If FILE does not exist: print an error message to stderr and exit with status 2.

`/workspace/sample.txt` is available for trying it out.
