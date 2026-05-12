"""Anti-detection engine for web scraping.

Provides request fingerprint rotation, User-Agent pool management,
request timing simulation, and referer chain forging to minimize
detection by anti-bot systems.
"""

from __future__ import annotations

import hashlib
import random
import time
from dataclasses import dataclass, field
from typing import Optional
from urllib.parse import urlparse


@dataclass
class BrowserProfile:
    """A complete browser fingerprint profile."""
    user_agent: str
    accept_language: str
    platform: str
    sec_ch_ua: str = ""
    viewport_width: int = 1920
    viewport_height: int = 1080
    screen_width: int = 1920
    screen_height: int = 1080
    color_depth: int = 24
    timezone_offset: int = -480  # UTC+8
    hardware_concurrency: int = 8
    device_memory: int = 8


@dataclass
class RequestProfile:
    """Profile for a single request."""
    headers: dict = field(default_factory=dict)
    delay_range: tuple[float, float] = (0.5, 2.0)
    referer: str = ""
    proxy: str = ""


class AntiDetectionEngine:
    """Anti-detection engine for web scraping.

    Features:
    - User-Agent pool with realistic browser profiles
    - Request timing simulation (human-like delays)
    - Referer chain forging
    - Header consistency enforcement
    - Fingerprint rotation per request
    """

    # Realistic User-Agent pool (updated 2025)
    UA_POOL = [
        # Chrome on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
        # Chrome on macOS
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        # Firefox on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:126.0) Gecko/20100101 Firefox/126.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
        # Firefox on macOS
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:126.0) Gecko/20100101 Firefox/126.0",
        # Safari on macOS
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
        # Edge on Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36 Edg/124.0.0.0",
        # Chrome on Linux
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    ]

    # Accept-Language pool
    LANG_POOL = [
        "en-US,en;q=0.9",
        "en-US,en;q=0.9,zh-CN;q=0.8,zh;q=0.7",
        "zh-CN,zh;q=0.9,en;q=0.8",
        "en-GB,en;q=0.9,en-US;q=0.8",
        "ja,en-US;q=0.9,en;q=0.8",
        "de,en-US;q=0.9,en;q=0.8",
        "fr,en-US;q=0.9,en;q=0.8",
        "ko,en-US;q=0.9,en;q=0.8",
        "es,en-US;q=0.9,en;q=0.8",
        "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
    ]

    # Platform mapping from UA
    PLATFORM_MAP = {
        "Windows NT 10.0": "Win32",
        "Macintosh": "MacIntel",
        "X11; Linux": "Linux x86_64",
    }

    def __init__(
        self,
        rotate_ua: bool = True,
        simulate_delay: bool = True,
        delay_range: tuple[float, float] = (0.5, 2.5),
        forge_referer: bool = True,
        consistent_headers: bool = True,
    ):
        self.rotate_ua = rotate_ua
        self.simulate_delay = simulate_delay
        self.delay_range = delay_range
        self.forge_referer = forge_referer
        self.consistent_headers = consistent_headers
        self._current_profile: Optional[BrowserProfile] = None
        self._referer_chain: list[str] = []
        self._request_count = 0
        self._session_fingerprint = self._generate_session_fp()

    def _generate_session_fp(self) -> str:
        """Generate a consistent session fingerprint."""
        return hashlib.md5(f"{time.time()}{random.random()}".encode()).hexdigest()[:12]

    def get_browser_profile(self, rotate: bool = True) -> BrowserProfile:
        """Get a browser profile, optionally rotating from the pool.

        Args:
            rotate: If True, generate a new random profile.
                    If False, reuse the current profile for consistency.

        Returns:
            BrowserProfile with consistent headers.
        """
        if not rotate and self._current_profile:
            return self._current_profile

        ua = random.choice(self.UA_POOL) if self.rotate_ua else self.UA_POOL[0]
        lang = random.choice(self.LANG_POOL)

        # Detect platform from UA
        platform = "Win32"
        for key, val in self.PLATFORM_MAP.items():
            if key in ua:
                platform = val
                break

        # Generate sec-ch-ua for Chrome
        sec_ch_ua = ""
        if "Chrome" in ua and "Edg/" not in ua:
            chrome_ver = self._extract_chrome_version(ua)
            sec_ch_ua = f'"Chromium";v="{chrome_ver}", "Google Chrome";v="{chrome_ver}", "Not-A.Brand";v="99"'
        elif "Edg/" in ua:
            edge_ver = self._extract_edge_version(ua)
            chrome_ver = self._extract_chrome_version(ua)
            sec_ch_ua = f'"Chromium";v="{chrome_ver}", "Microsoft Edge";v="{edge_ver}", "Not-A.Brand";v="99"'

        # Random viewport sizes
        viewports = [
            (1920, 1080), (1366, 768), (1536, 864), (1440, 900),
            (1280, 720), (1680, 1050), (2560, 1440), (1600, 900),
        ]
        vw, vh = random.choice(viewports)

        profile = BrowserProfile(
            user_agent=ua,
            accept_language=lang,
            platform=platform,
            sec_ch_ua=sec_ch_ua,
            viewport_width=vw,
            viewport_height=vh,
            screen_width=vw,
            screen_height=vh,
            hardware_concurrency=random.choice([4, 8, 12, 16]),
            device_memory=random.choice([4, 8, 16]),
        )

        if rotate or not self._current_profile:
            self._current_profile = profile

        return profile

    def _extract_chrome_version(self, ua: str) -> str:
        """Extract Chrome version from User-Agent string."""
        import re
        match = re.search(r'Chrome/(\d+\.\d+\.\d+\.\d+)', ua)
        return match.group(1) if match else "125.0.0.0"

    def _extract_edge_version(self, ua: str) -> str:
        """Extract Edge version from User-Agent string."""
        import re
        match = re.search(r'Edg/(\d+\.\d+\.\d+\.\d+)', ua)
        return match.group(1) if match else "125.0.0.0"

    def get_request_headers(self, url: str = "", method: str = "GET",
                            extra_headers: Optional[dict] = None) -> dict:
        """Generate anti-detection headers for a request.

        Args:
            url: Target URL (used for referer forging).
            method: HTTP method.
            extra_headers: Additional headers to merge.

        Returns:
            Complete headers dict with anti-detection features.
        """
        profile = self.get_browser_profile(rotate=self.rotate_ua)
        headers = {
            "User-Agent": profile.user_agent,
            "Accept": self._get_accept_header(method),
            "Accept-Language": profile.accept_language,
            "Accept-Encoding": "gzip, deflate, br",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Sec-Fetch-User": "?1",
        }

        # Add sec-ch-ua headers for Chrome
        if profile.sec_ch_ua:
            headers["sec-ch-ua"] = profile.sec_ch_ua
            headers["sec-ch-ua-mobile"] = "?0"
            headers["sec-ch-ua-platform"] = f'"{profile.platform}"'

        # Forge referer
        if self.forge_referer and url:
            referer = self._forge_referer(url)
            if referer:
                headers["Referer"] = referer
                headers["Sec-Fetch-Site"] = "cross-site" if referer else "none"

        # Merge extra headers
        if extra_headers:
            headers.update(extra_headers)

        self._request_count += 1
        return headers

    def _get_accept_header(self, method: str) -> str:
        """Get appropriate Accept header based on method."""
        if method.upper() == "GET":
            return "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
        return "application/json, text/plain, */*"

    def _forge_referer(self, target_url: str) -> str:
        """Generate a plausible referer for the target URL.

        Creates a referer that looks like the user navigated from
        a related page or search engine.
        """
        parsed = urlparse(target_url)
        domain = parsed.netloc

        # If we have a referer chain, use the last one from the same domain
        for ref in reversed(self._referer_chain):
            ref_domain = urlparse(ref).netloc
            if ref_domain == domain:
                return ref

        # Generate a plausible referer from the same domain
        if parsed.path and parsed.path != "/":
            # Refer from the homepage or a parent path
            path_parts = parsed.path.rstrip("/").split("/")
            if len(path_parts) > 1:
                parent_path = "/".join(path_parts[:-1])
                referer = f"{parsed.scheme}://{domain}{parent_path}/"
            else:
                referer = f"{parsed.scheme}://{domain}/"
        else:
            referer = ""

        # Occasionally forge a search engine referer
        if random.random() < 0.15:
            engines = [
                f"https://www.google.com/search?q={parsed.netloc}",
                f"https://www.bing.com/search?q={parsed.netloc}",
                f"https://duckduckgo.com/?q={parsed.netloc}",
            ]
            referer = random.choice(engines)

        self._referer_chain.append(target_url)
        # Keep chain manageable
        if len(self._referer_chain) > 50:
            self._referer_chain = self._referer_chain[-30:]

        return referer

    def wait(self, custom_range: Optional[tuple[float, float]] = None) -> float:
        """Simulate human-like delay between requests.

        Args:
            custom_range: Optional (min, max) delay range in seconds.

        Returns:
            Actual delay time in seconds.
        """
        if not self.simulate_delay:
            return 0.0

        lo, hi = custom_range or self.delay_range
        # Use a slightly right-skewed distribution for more natural timing
        delay = random.uniform(lo, hi)
        # Add occasional longer pauses (simulating reading)
        if random.random() < 0.1:
            delay += random.uniform(1.0, 3.0)

        time.sleep(delay)
        return round(delay, 2)

    def get_request_profile(self, url: str = "",
                            method: str = "GET") -> RequestProfile:
        """Get a complete request profile including headers and timing.

        Args:
            url: Target URL.
            method: HTTP method.

        Returns:
            RequestProfile with headers and delay configuration.
        """
        return RequestProfile(
            headers=self.get_request_headers(url, method),
            delay_range=self.delay_range,
            referer=self._forge_referer(url) if url else "",
        )

    @property
    def stats(self) -> dict:
        """Get engine statistics."""
        return {
            "request_count": self._request_count,
            "session_fingerprint": self._session_fingerprint,
            "referer_chain_length": len(self._referer_chain),
            "current_ua": self._current_profile.user_agent if self._current_profile else "",
            "rotate_ua": self.rotate_ua,
            "simulate_delay": self.simulate_delay,
        }

    def reset(self):
        """Reset engine state for a new session."""
        self._current_profile = None
        self._referer_chain = []
        self._request_count = 0
        self._session_fingerprint = self._generate_session_fp()
