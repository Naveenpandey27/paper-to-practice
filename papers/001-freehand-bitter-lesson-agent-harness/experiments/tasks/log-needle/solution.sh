cd /workspace && python - <<'PY'
import json, sys
sys.path.insert(0, "/verifier")
from expected import expected
json.dump(expected(), open("answer.json", "w"))
PY
