from webcompy.ports._browser._fetch import BrowserFetchPort


class TestCacheKeyDeterminism:
    def test_browser_cache_key_deterministic_for_bytes(self):
        port = object.__new__(BrowserFetchPort)
        body = bytes(range(256))
        first = port._cache_key("/api", "POST", body)
        second = port._cache_key("/api", "POST", bytes(range(256)))
        assert first == second
        assert str(body) not in first

    def test_browser_cache_key_keeps_text_bodies_readable(self):
        port = object.__new__(BrowserFetchPort)
        assert port._cache_key("/api", "POST", "hello") == "POST:/api:hello"
