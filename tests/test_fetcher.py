"""Tests for the fetcher engine."""

import pytest
import json
import time as time_mod
from unittest.mock import patch, MagicMock, PropertyMock
from webgrip.fetcher import StaticFetcher, StealthFetcher, AdaptiveFetcher, FetchResult


class TestStaticFetcher:
    """Tests for StaticFetcher."""

    def setup_method(self):
        self.fetcher = StaticFetcher(timeout=10.0)

    @patch("webgrip.fetcher.httpx.Client")
    def test_fetch_success(self, mock_client_cls):
        """Test successful fetch."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "<html><head><title>Test</title></head><body>Hello</body></html>"
        mock_response.headers = {"content-type": "text/html; charset=utf-8"}
        mock_response.url = "https://example.com"

        mock_client = MagicMock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = self.fetcher.fetch("https://example.com")

        assert result.ok
        assert result.status_code == 200
        assert result.soup is not None
        assert result.response_time >= 0

    @patch("webgrip.fetcher.httpx.Client")
    def test_fetch_json_response(self, mock_client_cls):
        """Test fetch with JSON response."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '{"key": "value"}'
        mock_response.headers = {"content-type": "application/json"}
        mock_response.url = "https://api.example.com/data"

        mock_client = MagicMock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = self.fetcher.fetch("https://api.example.com/data")

        assert result.ok
        assert result.soup is None  # Not parsed as HTML
        assert result.text == '{"key": "value"}'

    @patch("webgrip.fetcher.httpx.Client")
    def test_fetch_with_custom_headers(self, mock_client_cls):
        """Test fetch with custom headers."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "OK"
        mock_response.headers = {"content-type": "text/plain"}
        mock_response.url = "https://example.com"

        mock_client = MagicMock()
        mock_client.request.return_value = mock_response
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client_cls.return_value = mock_client

        result = self.fetcher.fetch(
            "https://example.com",
            headers={"X-Custom": "test"}
        )

        assert result.ok
        # Verify the custom header was passed
        call_kwargs = mock_client.request.call_args
        assert "headers" in call_kwargs.kwargs

    def test_fetch_result_ok(self):
        """Test FetchResult ok property."""
        ok_result = FetchResult(url="https://example.com", status_code=200)
        assert ok_result.ok

        not_found = FetchResult(url="https://example.com", status_code=404)
        assert not not_found.ok

        error_result = FetchResult(url="https://example.com", status_code=0, error="timeout")
        assert not error_result.ok


class TestStealthFetcher:
    """Tests for StealthFetcher."""

    def setup_method(self):
        self.fetcher = StealthFetcher(
            timeout=10.0,
            delay_range=(0.0, 0.0),
        )

    def test_antidetect_headers(self):
        """Test that anti-detection headers are generated."""
        self.fetcher.antidetect.simulate_delay = False
        headers = self.fetcher.antidetect.get_request_headers("https://example.com")

        assert "User-Agent" in headers
        assert "Sec-Fetch-Dest" in headers
        assert "Sec-Fetch-Mode" in headers

    def test_stats(self):
        """Test statistics."""
        self.fetcher.antidetect.simulate_delay = False
        self.fetcher.antidetect.get_request_headers("https://example.com")
        stats = self.fetcher.stats
        assert "request_count" in stats
        assert "session_fingerprint" in stats

    def test_reset(self):
        """Test reset."""
        self.fetcher.antidetect.simulate_delay = False
        self.fetcher.antidetect.get_request_headers("https://example.com")
        self.fetcher.reset()

        stats = self.fetcher.stats
        assert stats["request_count"] == 0


class TestAdaptiveFetcher:
    """Tests for AdaptiveFetcher."""

    def setup_method(self):
        self.fetcher = AdaptiveFetcher(timeout=10.0)
        self.fetcher.stealth.antidetect.simulate_delay = False

    def test_extract_metadata_with_real_soup(self):
        """Test metadata extraction with real BeautifulSoup."""
        from bs4 import BeautifulSoup

        html = """<html><head>
            <title>Test Page</title>
            <meta name="description" content="A test page">
            <meta property="og:title" content="OG Title">
            <meta property="og:image" content="https://example.com/img.png">
        </head><body></body></html>"""

        soup = BeautifulSoup(html, "lxml")
        result = FetchResult(
            url="https://example.com",
            status_code=200,
            html=html,
            soup=soup,
        )
        metadata = self.fetcher.extract_metadata(result)

        assert metadata["title"] == "Test Page"
        assert metadata["description"] == "A test page"
        assert metadata["og:title"] == "OG Title"

    def test_extract_links_with_real_soup(self):
        """Test link extraction with real BeautifulSoup."""
        from bs4 import BeautifulSoup

        html = """<html><body>
            <a href="/home">Home</a>
            <a href="https://other.com/page">External</a>
            <a href="#anchor">Anchor</a>
        </body></html>"""

        soup = BeautifulSoup(html, "lxml")
        result = FetchResult(
            url="https://example.com/page",
            status_code=200,
            html=html,
            soup=soup,
            final_url="https://example.com/page",
        )
        links = self.fetcher.extract_links(result)

        assert len(links) == 3
        assert links[0]["absolute_url"] == "https://example.com/home"
        assert links[1]["absolute_url"] == "https://other.com/page"

    def test_extract_data_with_real_soup(self):
        """Test data extraction with CSS selectors using real BeautifulSoup."""
        from bs4 import BeautifulSoup

        html = """<html><body>
            <div class="item">
                <h2 class="title">Product 1</h2>
                <span class="price">$10.00</span>
            </div>
            <div class="item">
                <h2 class="title">Product 2</h2>
                <span class="price">$20.00</span>
            </div>
        </body></html>"""

        soup = BeautifulSoup(html, "lxml")
        result = FetchResult(
            url="https://example.com",
            status_code=200,
            html=html,
            soup=soup,
        )
        ext_result = self.fetcher.extract(
            result,
            selectors={"name": "h2.title", "price": "span.price"},
            container_selector="div.item",
            label="products",
        )

        assert len(ext_result.data) == 2
        assert ext_result.data[0]["name"] == "Product 1"
        assert ext_result.data[0]["price"] == "$10.00"
        assert ext_result.data[1]["name"] == "Product 2"
        assert len(ext_result.fingerprints) > 0

    def test_extract_with_fallback(self):
        """Test extraction with fallback selectors provides merged results."""
        from bs4 import BeautifulSoup

        html = """<html><body>
            <div class="item">
                <h2 class="title">Product 1</h2>
                <span class="price">$10.00</span>
            </div>
        </body></html>"""

        soup = BeautifulSoup(html, "lxml")
        result = FetchResult(
            url="https://example.com",
            status_code=200,
            html=html,
            soup=soup,
        )

        # Primary: both selectors wrong
        ext_result = self.fetcher.extract_with_fallback(
            result,
            selectors={"name": "h2.wrong-class", "price": "span.wrong-class"},
            container_selector="div.item",
            label="test",
            fallback_selectors={"name": ["h2.title"], "price": ["span.price"]},
        )

        assert len(ext_result.data) == 1
        assert ext_result.data[0]["name"] == "Product 1"
        assert ext_result.data[0]["price"] == "$10.00"

    def test_export_fingerprints(self):
        """Test fingerprint export."""
        exported = self.fetcher.export_fingerprints()
        assert isinstance(exported, dict)

    def test_stats(self):
        """Test combined statistics."""
        stats = self.fetcher.stats
        assert "request_count" in stats
        assert "total_fingerprints" in stats

    def test_extract_links_with_pattern(self):
        """Test link extraction with URL pattern filter."""
        from bs4 import BeautifulSoup

        html = """<html><body>
            <a href="/home">Home</a>
            <a href="https://other.com/page">External</a>
            <a href="/about">About</a>
        </body></html>"""

        soup = BeautifulSoup(html, "lxml")
        result = FetchResult(
            url="https://example.com",
            status_code=200,
            html=html,
            soup=soup,
            final_url="https://example.com",
        )
        links = self.fetcher.extract_links(result, pattern=r"other\.com")

        assert len(links) == 1
        assert "other.com" in links[0]["absolute_url"]
