"""Tests for the fingerprint engine."""

import pytest
from unittest.mock import MagicMock
from webgrip.fingerprint import FingerprintEngine, ElementFingerprint


class MockElement:
    """Mock BeautifulSoup element for testing."""

    def __init__(self, name="div", attrs=None, text="", children=None, parent=None):
        self.name = name
        self.attrs = attrs or {}
        self._text = text
        self.children = children or []
        self.parent = parent
        self.string = text if text else None

    def get(self, key, default=None):
        return self.attrs.get(key, default)

    def get_text(self, strip=False):
        if strip:
            return self._text.strip()
        return self._text

    def __repr__(self):
        return f"<MockElement {self.name}>"


def _make_element_tree():
    """Create a mock element tree: html > body > div.main > h1."""
    html = MockElement(name="html")
    body = MockElement(name="body", parent=html)
    html.children = [body]
    div = MockElement(name="div", attrs={"class": ["main"]}, parent=body)
    body.children = [div]
    return html, body, div


class TestFingerprintEngine:
    """Tests for FingerprintEngine."""

    def setup_method(self):
        self.engine = FingerprintEngine()

    def test_generate_basic_fingerprint(self):
        """Test basic fingerprint generation."""
        html, body, div = _make_element_tree()
        elem = MockElement(name="h1", attrs={"class": ["title"]}, text="Hello World", parent=div)
        div.children = [elem]

        fp = self.engine.generate(elem, label="test")

        assert fp.label == "test"
        assert fp.tag_path != ""
        assert fp.text_hash != ""
        assert fp.combined_hash != ""
        assert 0 < fp.confidence <= 1.0

    def test_generate_with_id(self):
        """Test fingerprint generation with element ID captured in attr_hash."""
        html, body, div = _make_element_tree()
        elem = MockElement(name="section", attrs={"id": "main-content"}, text="Content here", parent=div)
        div.children = [elem]

        fp = self.engine.generate(elem)

        # ID is captured in attr_hash (more reliable than tag path)
        assert fp.attr_hash != ""
        assert "section" in fp.tag_path

    def test_text_hash_normalization(self):
        """Test text hash normalization."""
        html, body, div = _make_element_tree()

        elem1 = MockElement(name="p", text="Hello  World", parent=div)
        elem2 = MockElement(name="p", text="hello  world", parent=div)

        fp1 = self.engine.generate(elem1)
        fp2 = self.engine.generate(elem2)

        # Both should produce same text hash (lowercase, normalized whitespace)
        assert fp1.text_hash == fp2.text_hash

    def test_attr_hash_with_multiple_attrs(self):
        """Test attribute hash with multiple attributes."""
        html, body, div = _make_element_tree()
        elem = MockElement(
            name="button",
            attrs={"class": ["btn", "primary"], "data-testid": "submit-btn", "type": "submit"},
            text="Submit",
            parent=div,
        )
        div.children = [elem]

        fp = self.engine.generate(elem)

        assert fp.attr_hash != ""

    def test_confidence_scoring(self):
        """Test confidence scoring."""
        html, body, div = _make_element_tree()

        # Element with more info should have higher confidence
        rich_elem = MockElement(
            name="article",
            attrs={"class": ["post"], "id": "post-1"},
            text="This is a long article content",
            parent=div,
        )
        poor_elem = MockElement(name="div", text="", parent=div)

        fp_rich = self.engine.generate(rich_elem)
        fp_poor = self.engine.generate(poor_elem)

        assert fp_rich.confidence > fp_poor.confidence

    def test_export_import_fingerprints(self):
        """Test fingerprint export and import."""
        html, body, div = _make_element_tree()
        elem = MockElement(name="h2", attrs={"class": ["subtitle"]}, text="Test Title", parent=div)
        div.children = [elem]

        fp = self.engine.generate(elem, label="test")

        exported = self.engine.export_fingerprints([fp])
        assert len(exported) == 1
        assert exported[0]["label"] == "test"
        assert exported[0]["combined_hash"] == fp.combined_hash

        imported = self.engine.import_fingerprints(exported)
        assert len(imported) == 1
        assert imported[0].combined_hash == fp.combined_hash

    def test_path_similarity(self):
        """Test tag path similarity calculation."""
        sim = self.engine._path_similarity(
            "html > body > div.main > h1:nth-child(1)",
            "html > body > div.main > h1:nth-child(1)"
        )
        assert sim == 1.0

        sim2 = self.engine._path_similarity(
            "html > body > div.main > h1:nth-child(1)",
            "html > body > div.content > h1:nth-child(2)"
        )
        assert 0 < sim2 < 1.0

    def test_empty_element(self):
        """Test fingerprint for empty element."""
        html, body, div = _make_element_tree()
        elem = MockElement(name="span", text="", parent=div)
        div.children = [elem]

        fp = self.engine.generate(elem)

        assert fp.tag_path != ""
        assert fp.text_hash == ""


class TestElementFingerprint:
    """Tests for ElementFingerprint dataclass."""

    def test_compute_combined(self):
        """Test combined hash computation."""
        fp = ElementFingerprint(
            tag_path="html > body > h1",
            text_hash="abc123",
            attr_hash="def456",
        )
        combined = fp.compute_combined()

        assert combined != ""
        assert len(combined) == 16

    def test_compute_combined_deterministic(self):
        """Test that combined hash is deterministic."""
        fp1 = ElementFingerprint(tag_path="a", text_hash="b", attr_hash="c")
        fp2 = ElementFingerprint(tag_path="a", text_hash="b", attr_hash="c")

        assert fp1.compute_combined() == fp2.compute_combined()
