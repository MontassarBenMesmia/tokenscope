"""Wait for a local OpenAI-compatible server, then check its responses."""

import time
import requests

url = "http://127.0.0.1:18080/v1"
for attempt in range(120):
    try:
        if requests.get(url + "/models", timeout=2).ok:
            break
    except requests.RequestException:
        pass
    time.sleep(3)
else:
    raise SystemExit("Server did not become ready")
res = requests.post(
    url + "/chat/completions",
    timeout=90,
    json={
        "model": "qwen-cpu",
        "messages": [{"role": "user", "content": "What is 7 plus 5?"}],
        "temperature": 0,
        "max_tokens": 16,
    },
)
res.raise_for_status()
print(res.json()["choices"][0]["message"]["content"])
assert res.json()["usage"]["completion_tokens"] > 0
