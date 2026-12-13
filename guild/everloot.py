"""Read-only Everloot client. No guild or character data is sent."""
import json
import time
from threading import Lock
from urllib.request import Request, urlopen

URL = "https://everloot.app/mcp/public"
TTL = 3600
_cache = {}
_lock = Lock()
_ALLOWED = {"talent_tree", "profession_path"}

class EverlootUnavailable(RuntimeError):
    pass

def lookup(tool, **arguments):
    if tool not in _ALLOWED:
        raise ValueError("Unsupported Everloot tool")
    key = (tool, json.dumps(arguments, sort_keys=True))
    with _lock:
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < TTL:
            return json.loads(cached[1])
    payload = json.dumps({"jsonrpc":"2.0","id":1,"method":"tools/call",
                          "params":{"name":tool,"arguments":arguments}}).encode()
    request = Request(URL, data=payload, headers={
        "Content-Type":"application/json",
        "Accept":"application/json, text/event-stream"}, method="POST")
    try:
        with urlopen(request, timeout=8) as response:
            raw = response.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError("Response too large")
        body = raw.decode()
        if body.lstrip().startswith("{"):
            reply = json.loads(body)
        else:
            replies = [json.loads(line[5:].strip()) for line in body.splitlines()
                       if line.startswith("data:")]
            reply = next(r for r in replies if isinstance(r, dict) and r.get("id") == 1)
        if not isinstance(reply, dict):
            raise ValueError("Invalid response envelope")
        result = reply["result"]
        if not isinstance(result, dict) or result.get("isError"):
            raise ValueError("Remote tool error")
        data = result.get("structuredContent")
        if data is None:
            data = json.loads(next(c["text"] for c in result["content"] if c["type"] == "text"))
        if not isinstance(data, dict) or data.get("connected") is False:
            raise ValueError("Data unavailable")
        encoded = json.dumps(data)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, StopIteration) as exc:
        raise EverlootUnavailable("Everloot data temporarily unavailable") from exc
    with _lock:
        if len(_cache) >= 128:
            _cache.pop(next(iter(_cache)))
        _cache[key] = (time.monotonic(), encoded)
    return json.loads(encoded)

def talent_tree(character_class):
    if character_class not in {"warrior","paladin","hunter","rogue","priest","shaman","mage","warlock","druid"}:
        raise ValueError("Unsupported class")
    return lookup("talent_tree", **{"class": character_class, "builds": True})

def profession_path(profession, start, end):
    if not isinstance(profession, str) or not 1 <= len(profession) <= 40:
        raise ValueError("Invalid profession")
    if not 1 <= start < end <= 500:
        raise ValueError("Invalid skill range")
    return lookup("profession_path", profession=profession, fromSkill=start, toSkill=end)
