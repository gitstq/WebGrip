"""Tests for the anti-detection engine."""

import pytest
from webgrip.antidetect import AntiDetectionEngine, BrowserProfile


class TestAntiDetectionEngine:
    """Tests for AntiDetectionEngine."""

    def setup_method(self):
        self.engine = AntiDetectionEngine(
            rotate_ua=True,
            simulate_delay=False,  # Disable delays for testing
            forge_referer=True,
        )

    def test_get_browser_profile(self):
        """Test browser profile generation."""
        profile = self.engine.get_browser_profile()

        assert isinstance(profile, BrowserProfile)
        assert profile.user_agent != ""
        assert profile.accept_language != ""
        assert profile.platform != ""

    def test_ua_rotation(self):
        """Test User-Agent rotation."""
        uas = set()
        for _ in range(20):
            profile = self.engine.get_browser_profile()
            uas.add(profile.user_agent)

        # With 20 iterations, should get multiple different UAs
        assert len(uas) > 1

    def test_consistent_profile(self):
        """Test profile consistency when rotation is disabled."""
        self.engine.rotate_ua = False
        p1 = self.engine.get_browser_profile(rotate=False)
        p2 = self.engine.get_browser_profile(rotate=False)

        assert p1.user_agent == p2.user_agent

    def test_request_headers(self):
        """Test request header generation."""
        headers = self.engine.get_request_headers("https://example.com/page")

        assert "User-Agent" in headers
        assert "Accept" in headers
        assert "Accept-Language" in headers
        assert "Sec-Fetch-Dest" in headers
        assert headers["User-Agent"] != ""

    def test_referer_forging(self):
        """Test referer forging."""
        headers = self.engine.get_request_headers("https://example.com/about")

        # Referer should be set
        assert "Referer" in headers

    def test_extra_headers_merge(self):
        """Test extra headers are merged."""
        headers = self.engine.get_request_headers(
            "https://example.com",
            extra_headers={"X-Custom": "test-value"}
        )

        assert headers.get("X-Custom") == "test-value"

    def test_wait_disabled(self):
        """Test wait is skipped when disabled."""
        self.engine.simulate_delay = False
        delay = self.engine.wait()

        assert delay == 0.0

    def test_wait_enabled(self):
        """Test wait returns positive delay when enabled."""
        self.engine.simulate_delay = True
        self.engine.delay_range = (0.01, 0.02)  # Very short for testing
        delay = self.engine.wait()

        assert delay >= 0.01

    def test_stats(self):
        """Test statistics tracking."""
        self.engine.get_request_headers("https://example.com")
        self.engine.get_request_headers("https://example.com")

        stats = self.engine.stats
        assert stats["request_count"] == 2
        assert stats["session_fingerprint"] != ""

    def test_reset(self):
        """Test engine reset."""
        self.engine.get_request_headers("https://example.com")
        self.engine.reset()

        stats = self.engine.stats
        assert stats["request_count"] == 0

    def test_chrome_sec_ch_ua(self):
        """Test sec-ch-ua header for Chrome."""
        headers = self.engine.get_request_headers("https://example.com")

        # Check if Chrome UA was selected and has sec-ch-ua
        if "Chrome" in headers.get("User-Agent", "") and "Edg/" not in headers.get("User-Agent", ""):
            assert "sec-ch-ua" in headers

    def test_platform_detection(self):
        """Test platform detection from UA."""
        profile = self.engine.get_browser_profile()

        if "Windows" in profile.user_agent:
            assert profile.platform == "Win32"
        elif "Macintosh" in profile.user_agent:
            assert profile.platform == "MacIntel"
        elif "Linux" in profile.user_agent:
            assert "Linux" in profile.platform


class TestBrowserProfile:
    """Tests for BrowserProfile dataclass."""

    def test_profile_creation(self):
        """Test browser profile creation."""
        profile = BrowserProfile(
            user_agent="Test/1.0",
            accept_language="en-US",
            platform="Win32",
        )

        assert profile.user_agent == "Test/1.0"
        assert profile.viewport_width == 1920
