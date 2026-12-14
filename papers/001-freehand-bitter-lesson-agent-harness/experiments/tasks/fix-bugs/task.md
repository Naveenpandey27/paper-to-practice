The package in `/workspace/inventory` has bugs. `cd /workspace && python -m unittest discover -s tests` shows some of them.

Fix the bugs in `inventory/store.py` so the package behaves as its method names and docstrings-by-convention suggest
(the visible tests are not exhaustive; hidden tests also check `undo` and `low_stock`). Do not edit the tests.
