`/workspace/logs/app.log` is a large application log (one event per line).

Answer three questions and write them to `/workspace/answer.json` as
`{"billing_errors": <int>, "slowest_auth_request": "<request_id>", "most_common_error_code": "<code>"}`:

1. How many `ERROR` lines come from `service=billing`?
2. Which `request_id` from `service=auth` has the highest `latency_ms`? (ties: the first one in the file)
3. Which `code=` value appears most often across all `ERROR` lines?
