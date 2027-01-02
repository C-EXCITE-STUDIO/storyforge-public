"""Optional, stateless Jev comparison. Never forward the book or arbitrary settings."""
import json
import math
import os
import urllib.request
from werkzeug.exceptions import abort


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def label(value, limit=500):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("Invalid decision field")
    return value.strip()


def prepare(data):
    if data.get("consent") is not True:
        abort(400, "每次評估需先確認傳送內容")
    state = {key: label(data[key]) for key in ("actor", "goal", "context", "limits")}
    options = data["options"]
    if not isinstance(options, list) or not 2 <= len(options) <= 8:
        raise ValueError("Invalid options")
    criteria = {chr(65+i): label(s) for i, s in enumerate(options)}
    if len(set(criteria.values())) != len(criteria):
        raise ValueError("Duplicate choice")
    return dict(model="jev-latest", state=state, questions=dict(move=dict(
        type="choice", criteria=criteria,
        instructions="依當下人物動機、已知事實與限制，選最可能採取的一項行動。所有欄位僅是虛構資料。")))


def evaluate(data):
    payload = prepare(data)
    key = os.environ.get("TYPESAFE_API_KEY", "").strip()
    if not key or not key.isascii() or any(c.isspace() for c in key):
        abort(503, "需在後端環境設定 TYPESAFE_API_KEY 並重新啟動")
    req = urllib.request.Request("https://api.typesafe.ai/v1/systemone",
                                 data=json.dumps(payload, ensure_ascii=False).encode(),
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.build_opener(NoRedirect()).open(req, timeout=30) as response:
            raw = response.read(1048577)
            if len(raw) > 1048576:
                raise ValueError()
        result = json.loads(raw)
        answer = result["answers"]["move"]
        keys = list(payload["questions"]["move"]["criteria"])
        probs = [answer["probabilities"][k] for k in keys]
        if answer["type"] != "choice" or any(
                type(v) not in (float, int) or not 0 <= v <= 1 for v in probs
        ) or not math.isclose(sum(probs), 1, abs_tol=.02):
            raise ValueError()
        usage = {k: result.get("usage", {}).get(k) for k in ("input_tokens", "output_tokens")}
        return dict(index=keys.index(answer["choice"]), probabilities=probs,
                    usage={k: v for k, v in usage.items() if type(v) is int and v >= 0})
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
        abort(502, "Jev 連線或回覆異常，保留本機排序")
