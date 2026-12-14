python /workspace/crunch.py | awk '/^DIGEST/{print $2}' > /workspace/answer.txt
