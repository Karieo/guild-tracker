import json
from unittest.mock import patch, MagicMock
import pytest
from guild import everloot

@pytest.fixture(autouse=True)
def clear_cache():
    everloot._cache.clear()
    yield
    everloot._cache.clear()

def response(payload):
    mock = MagicMock()
    mock.__enter__.return_value.read.return_value = json.dumps(payload).encode()
    return mock

@pytest.mark.parametrize("payload", [
    None, [], {"result": None}, {"result": []},
    {"result": {"isError": True}},
    {"result": {"structuredContent": {"connected": False}}},
    {"result": {"content": [None]}},
])
def test_invalid_response(payload):
    with patch.object(everloot, "urlopen", return_value=response(payload)):
        with pytest.raises(everloot.EverlootUnavailable):
            everloot.talent_tree("mage")

def test_cache():
    with patch.object(everloot, "urlopen", return_value=response(
        {"result": {"structuredContent": {"nodes": []}}}
    )) as request:
        everloot.talent_tree("mage")["nodes"].append(1)
        assert everloot.talent_tree("mage") == {"nodes": []}
        assert request.call_count == 1

def test_timeout():
    with patch.object(everloot, "urlopen", side_effect=TimeoutError):
        with pytest.raises(everloot.EverlootUnavailable):
            everloot.talent_tree("mage")

def test_invalid_range():
    with pytest.raises(ValueError):
        everloot.profession_path("Blacksmithing", 150, 1)
