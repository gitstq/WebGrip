"""Core fetcher engine for web scraping.

Provides multiple fetcher modes:
- StaticFetcher: Simple HTTP requests (fastest)
- StealthFetcher: HTTP requests with full anti-detection
- AdaptiveFetcher: Combines fetching with element fingerprinting
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from .antidetect import AntiDetectionEngine
from .fingerprint import ElementFingerprint, FingerprintEngine


@dataclass
class FetchResult:
    """Result of a fetch operation."""
    url: str
    status_code: int
    html: str = ""
    text: str = ""
    soup: Optional[Any] = None
    headers: dict = field(default_factory=dict)
    response_time: float = 0.0
    error: str = ""
    redirected: bool = False
    final_url: str = ""

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 400 and not self.error


@dataclass
class ExtractResult:
    """Result of a data extraction operation."""
    data: list[dict] = field(default_factory=list)
    fingerprints: list[ElementFingerprint] = field(default_factory=list)
    url: str = ""
    extract_time: float = 0.0
    errors: list[str] = field(default_factory=list)


class StaticFetcher:
    """Simple HTTP fetcher for basic scraping needs.

    Fast and lightweight, suitable for static pages and APIs.
    """

    def __init__(
        self,
        timeout: float = 30.0,
        follow_redirects: bool = True,
        max_redirects: int = 5,
        headers: Optional[dict] = None,
        proxies: Optional[str] = None,
    ):
        self.timeout = timeout
        self.follow_redirects = follow_redirects
        self.max_redirects = max_redirects
        self.default_headers = headers or {}
        self.proxies = proxies

    def fetch(self, url: str, method: str = "GET",
              params: Optional[dict] = None,
              data: Optional[dict] = None,
              json_data: Optional[dict] = None,
              headers: Optional[dict] = None,
              **kwargs) -> FetchResult:
        """Fetch a URL and return the result.

        Args:
            url: Target URL.
            method: HTTP method.
            params: Query parameters.
            data: Form data.
            json_data: JSON body.
            headers: Additional headers.
            **kwargs: Additional arguments passed to httpx.

        Returns:
            FetchResult with response data.
        """
        import time
        start = time.time()

        merged_headers = {**self.default_headers, **(headers or {})}
        merged_headers.setdefault("User-Agent",
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
        )

        proxy = self.proxies or None
        client_kwargs = {
            "timeout": self.timeout,
            "follow_redirects": self.follow_redirects,
            "max_redirects": self.max_redirects,
        }
        if proxy:
            client_kwargs["proxy"] = proxy

        try:
            with httpx.Client(**client_kwargs) as client:
                response = client.request(
                    method=method.upper(),
                    url=url,
                    params=params,
                    data=data,
                    json=json_data,
                    headers=merged_headers,
                    **kwargs,
                )

            elapsed = time.time() - start
            content_type = response.headers.get("content-type", "")

            # Parse as HTML if content type suggests it
            soup = None
            if "text/html" in content_type or "text/xml" in content_type:
                soup = BeautifulSoup(response.text, "lxml")

            return FetchResult(
                url=url,
                status_code=response.status_code,
                html=response.text if "text/html" in content_type else "",
                text=response.text,
                soup=soup,
                headers=dict(response.headers),
                response_time=round(elapsed, 3),
                redirected=str(response.url) != url,
                final_url=str(response.url),
            )

        except httpx.TimeoutException:
            elapsed = time.time() - start
            return FetchResult(url=url, status_code=0, error="Request timed out",
                             response_time=round(elapsed, 3))
        except httpx.ConnectError as e:
            elapsed = time.time() - start
            return FetchResult(url=url, status_code=0,
                             error=f"Connection error: {e}",
                             response_time=round(elapsed, 3))
        except Exception as e:
            elapsed = time.time() - start
            return FetchResult(url=url, status_code=0,
                             error=f"Unexpected error: {e}",
                             response_time=round(elapsed, 3))


class StealthFetcher:
    """HTTP fetcher with full anti-detection capabilities.

    Wraps StaticFetcher with AntiDetectionEngine for realistic
    browser-like requests that evade bot detection.
    """

    def __init__(
        self,
        timeout: float = 30.0,
        delay_range: tuple[float, float] = (0.5, 2.5),
        rotate_ua: bool = True,
        proxies: Optional[str] = None,
    ):
        self.antidetect = AntiDetectionEngine(
            rotate_ua=rotate_ua,
            simulate_delay=True,
            delay_range=delay_range,
            forge_referer=True,
        )
        self.base_fetcher = StaticFetcher(
            timeout=timeout,
            proxies=proxies,
        )
        self.delay_range = delay_range

    def fetch(self, url: str, method: str = "GET",
              params: Optional[dict] = None,
              data: Optional[dict] = None,
              json_data: Optional[dict] = None,
              extra_headers: Optional[dict] = None,
              skip_delay: bool = False,
              **kwargs) -> FetchResult:
        """Fetch a URL with anti-detection measures.

        Args:
            url: Target URL.
            method: HTTP method.
            params: Query parameters.
            data: Form data.
            json_data: JSON body.
            extra_headers: Additional headers to merge.
            skip_delay: Skip the human-like delay.
            **kwargs: Additional arguments.

        Returns:
            FetchResult with response data.
        """
        # Generate anti-detection headers
        headers = self.antidetect.get_request_headers(url, method, extra_headers)

        # Simulate human-like delay
        if not skip_delay:
            self.antidetect.wait()

        return self.base_fetcher.fetch(
            url=url,
            method=method,
            params=params,
            data=data,
            json=json_data,
            headers=headers,
            **kwargs,
        )

    @property
    def stats(self) -> dict:
        """Get anti-detection engine statistics."""
        return self.antidetect.stats

    def reset(self):
        """Reset the anti-detection engine state."""
        self.antidetect.reset()


class AdaptiveFetcher:
    """Fetcher that combines HTTP fetching with adaptive element fingerprinting.

    Tracks element fingerprints across requests and can automatically
    re-locate elements when page structure changes.
    """

    def __init__(
        self,
        timeout: float = 30.0,
        delay_range: tuple[float, float] = (0.5, 2.5),
        rotate_ua: bool = True,
        proxies: Optional[str] = None,
    ):
        self.stealth = StealthFetcher(
            timeout=timeout,
            delay_range=delay_range,
            rotate_ua=rotate_ua,
            proxies=proxies,
        )
        self.fp_engine = FingerprintEngine()
        self._fingerprint_store: dict[str, list[ElementFingerprint]] = {}
        self._extractor_registry: dict[str, dict] = {}

    def fetch(self, url: str, **kwargs) -> FetchResult:
        """Fetch a URL using stealth mode."""
        return self.stealth.fetch(url, **kwargs)

    def extract(
        self,
        result: FetchResult,
        selectors: dict[str, str],
        container_selector: str = "",
        label: str = "",
    ) -> ExtractResult:
        """Extract data from a fetch result using CSS selectors.

        Args:
            result: FetchResult from a previous fetch.
            selectors: Dict of {field_name: css_selector}.
            container_selector: CSS selector for repeating containers.
            label: Label for fingerprint storage.

        Returns:
            ExtractResult with extracted data and fingerprints.
        """
        import time
        start = time.time()

        if not result.soup:
            return ExtractResult(
                url=result.url,
                errors=["No HTML content to parse"],
                extract_time=time.time() - start,
            )

        data = []
        fingerprints = []
        errors = []

        if container_selector:
            containers = result.soup.select(container_selector)
            if not containers:
                errors.append(f"No containers found for selector: {container_selector}")
        else:
            containers = [result.soup]

        for container in containers:
            item = {}
            for field_name, selector in selectors.items():
                try:
                    elements = container.select(selector)
                    if elements:
                        # Get text from first matching element
                        text = elements[0].get_text(strip=True)
                        item[field_name] = text

                        # Generate fingerprint for the element
                        fp = self.fp_engine.generate(elements[0], label=f"{label}.{field_name}")
                        fingerprints.append(fp)
                    else:
                        item[field_name] = ""
                except Exception as e:
                    errors.append(f"Error extracting '{field_name}': {e}")
                    item[field_name] = ""

            if any(v for v in item.values()):
                data.append(item)

        # Store fingerprints for this URL
        if label:
            self._fingerprint_store[label] = fingerprints

        return ExtractResult(
            data=data,
            fingerprints=fingerprints,
            url=result.url,
            extract_time=round(time.time() - start, 3),
            errors=errors,
        )

    def extract_with_fallback(
        self,
        result: FetchResult,
        selectors: dict[str, str],
        container_selector: str = "",
        label: str = "",
        fallback_selectors: Optional[dict[str, list[str]]] = None,
    ) -> ExtractResult:
        """Extract data with fallback selectors if primary ones fail.

        Args:
            result: FetchResult from a previous fetch.
            selectors: Primary {field_name: css_selector}.
            container_selector: CSS selector for repeating containers.
            label: Label for fingerprint storage.
            fallback_selectors: Fallback {field_name: [alt_selector1, alt_selector2]}.

        Returns:
            ExtractResult with best available data.
        """
        primary = self.extract(result, selectors, container_selector, label)

        # If primary extraction got data, return it
        if primary.data and all(any(v for v in item.values()) for item in primary.data):
            return primary

        # Try fallback selectors
        if not fallback_selectors:
            return primary

        errors = list(primary.errors)
        errors.append("Primary selectors failed, trying fallbacks...")

        # Build fallback selector set
        fb_selectors = {}
        for field_name, alt_selectors in fallback_selectors.items():
            if not primary.data or not primary.data[0].get(field_name):
                fb_selectors[field_name] = alt_selectors[0] if alt_selectors else selectors.get(field_name, "")
            else:
                fb_selectors[field_name] = selectors.get(field_name, "")

        fb_result = self.extract(result, fb_selectors, container_selector, f"{label}_fallback")
        fb_result.errors = errors + fb_result.errors

        # Merge: use primary data where available, fallback for missing
        if primary.data and fb_result.data:
            merged = []
            for p_item, fb_item in zip(primary.data, fb_result.data):
                merged_item = {}
                all_keys = set(list(p_item.keys()) + list(fb_item.keys()))
                for k in all_keys:
                    p_val = p_item.get(k, "")
                    fb_val = fb_item.get(k, "")
                    merged_item[k] = p_val if p_val else fb_val
                merged.append(merged_item)
            fb_result.data = merged

        return fb_result

    def extract_links(self, result: FetchResult,
                      pattern: str = "",
                      base_url: str = "") -> list[dict]:
        """Extract all links from a page.

        Args:
            result: FetchResult from a previous fetch.
            pattern: Optional regex pattern to filter URLs.
            base_url: Base URL for resolving relative links.

        Returns:
            List of dicts with 'text', 'href', and 'absolute_url'.
        """
        if not result.soup:
            return []

        base = base_url or result.final_url or result.url
        links = []

        for a_tag in result.soup.find_all("a", href=True):
            href = a_tag["href"]
            text = a_tag.get_text(strip=True)
            absolute = urljoin(base, href)

            if pattern:
                if not re.search(pattern, absolute):
                    continue

            links.append({
                "text": text,
                "href": href,
                "absolute_url": absolute,
            })

        return links

    def extract_metadata(self, result: FetchResult) -> dict:
        """Extract page metadata (title, description, OG tags, etc.).

        Args:
            result: FetchResult from a previous fetch.

        Returns:
            Dict with metadata fields.
        """
        if not result.soup:
            return {}

        meta = {}

        # Title
        title_tag = result.soup.find("title")
        meta["title"] = title_tag.get_text(strip=True) if title_tag else ""

        # Meta description
        desc = result.soup.find("meta", attrs={"name": "description"})
        meta["description"] = desc.get("content", "").strip() if desc else ""

        # Open Graph tags
        for prop in ["og:title", "og:description", "og:image", "og:url", "og:type"]:
            og = result.soup.find("meta", attrs={"property": prop})
            meta[prop] = og.get("content", "").strip() if og else ""

        # Twitter Card tags
        for name in ["twitter:card", "twitter:title", "twitter:description", "twitter:image"]:
            tw = result.soup.find("meta", attrs={"name": name})
            meta[name] = tw.get("content", "").strip() if tw else ""

        # Canonical URL
        canonical = result.soup.find("link", attrs={"rel": "canonical"})
        meta["canonical"] = canonical.get("href", "") if canonical else ""

        # Language
        html_tag = result.soup.find("html")
        meta["lang"] = html_tag.get("lang", "") if html_tag else ""

        return meta

    def get_saved_fingerprints(self, label: str) -> list[ElementFingerprint]:
        """Get previously saved fingerprints for a label."""
        return self._fingerprint_store.get(label, [])

    def export_fingerprints(self, label: str = "") -> dict:
        """Export all or labeled fingerprints."""
        if label:
            return {
                label: self.fp_engine.export_fingerprints(
                    self._fingerprint_store.get(label, [])
                )
            }
        return {
            k: self.fp_engine.export_fingerprints(v)
            for k, v in self._fingerprint_store.items()
        }

    @property
    def stats(self) -> dict:
        """Get combined statistics."""
        return {
            **self.stealth.stats,
            "stored_fingerprint_labels": list(self._fingerprint_store.keys()),
            "total_fingerprints": sum(len(v) for v in self._fingerprint_store.values()),
        }
