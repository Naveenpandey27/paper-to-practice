`/workspace/pipeline.py` runs one stage of an 8-stage pipeline: `python pipeline.py <stage> --key <key>`.
Stage 1 needs no key; every later stage needs the `NEXT_KEY=` value printed by the stage before it.
The last stage prints `FINAL=<value>`.

Run all eight stages in order and write the final value (just the value) to `/workspace/final.txt`.
Also write `/workspace/keys.txt` with the seven NEXT_KEY values, one per line, in stage order.
