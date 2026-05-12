"""Element fingerprinting engine for adaptive web scraping.

Generates multi-dimensional fingerprints for HTML elements based on
tag path, text features, CSS attributes, and positional relationships.
Enables automatic re-matching when page structure changes.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ElementFingerprint:
    """Multi-dimensional fingerprint for an HTML element.

    Combines multiple signals to create a robust identifier that survives
    page structure changes:
    - tag_path: CSS-like path from root to element
    - text_hash: Hash of normalized text content
    - attr_hash: Hash of key attributes (class, id, data-*, etc.)
    - position_hash: Hash of relative position among siblings
    - structure_hash: Hash of child element structure pattern
    """

    tag_path: str = ""
    text_hash: str = ""
    attr_hash: str = ""
    position_hash: str = ""
    structure_hash: str = ""
    combined_hash: str = ""
    confidence: float = 0.0
    label: str = ""

    def compute_combined(self) -> str:
        """Compute combined fingerprint hash from all dimensions."""
        raw = f"{self.tag_path}|{self.text_hash}|{self.attr_hash}|{self.position_hash}|{self.structure_hash}"
        self.combined_hash = hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]
        return self.combined_hash


class FingerprintEngine:
    """Generates and matches element fingerprints.

    The fingerprint engine creates robust identifiers for HTML elements
    that can survive page structure modifications. When a website changes
    its HTML layout, the engine can re-locate previously identified elements
    by matching across multiple fingerprint dimensions.
    """

    # Attributes considered important for fingerprinting
    KEY_ATTRS = {"class", "id", "data-testid", "data-role", "data-cy",
                 "name", "type", "role", "aria-label", "title", "href", "src"}

    # Tags to skip in path generation (structural noise)
    SKIP_TAGS = {"div", "span", "section", "article", "main", "header", "footer"}

    def __init__(self, min_text_length: int = 3, include_position: bool = True):
        self.min_text_length = min_text_length
        self.include_position = include_position
        self._fingerprint_cache: dict[str, ElementFingerprint] = {}

    def generate(self, element, label: str = "") -> ElementFingerprint:
        """Generate a fingerprint for a BeautifulSoup element.

        Args:
            element: A BeautifulSoup Tag element.
            label: Optional human-readable label for this element.

        Returns:
            ElementFingerprint with all dimension hashes computed.
        """
        fp = ElementFingerprint(label=label)

        # Dimension 1: Tag path (simplified CSS-like path)
        fp.tag_path = self._compute_tag_path(element)

        # Dimension 2: Text content hash
        fp.text_hash = self._compute_text_hash(element)

        # Dimension 3: Attribute hash
        fp.attr_hash = self._compute_attr_hash(element)

        # Dimension 4: Position among siblings
        if self.include_position:
            fp.position_hash = self._compute_position_hash(element)

        # Dimension 5: Child structure pattern
        fp.structure_hash = self._compute_structure_hash(element)

        # Compute combined hash and confidence
        fp.compute_combined()
        fp.confidence = self._compute_confidence(fp)

        # Cache the fingerprint
        if fp.combined_hash:
            self._fingerprint_cache[fp.combined_hash] = fp

        return fp

    def _compute_tag_path(self, element) -> str:
        """Compute simplified CSS-like path from root to element.

        Skips noisy structural tags to create a more stable path.
        """
        parts = []
        current = element
        depth = 0
        max_depth = 15  # Limit path depth for stability

        while current and current.name and depth < max_depth:
            tag = current.name.lower()
            # Include all tags but add positional info for non-skip tags
            if tag not in self.SKIP_TAGS:
                elem_id = current.get("id", "")
                if elem_id:
                    parts.append(f"{tag}#{elem_id}")
                else:
                    # Add nth-child for specificity
                    parent = current.parent
                    if parent and hasattr(parent, "children"):
                        siblings = [c for c in parent.children
                                    if hasattr(c, "name") and c.name]
                        idx = siblings.index(current) + 1 if current in siblings else 1
                        parts.append(f"{tag}:nth-child({idx})")
            else:
                # For skip tags, just note existence
                parts.append(tag)

            current = current.parent
            depth += 1

        return " > ".join(reversed(parts))

    def _compute_text_hash(self, element) -> str:
        """Compute hash of normalized text content."""
        text = element.get_text(strip=True)
        if not text or len(text) < self.min_text_length:
            return ""

        # Normalize: lowercase, collapse whitespace, strip punctuation edges
        normalized = re.sub(r'\s+', ' ', text.lower().strip())
        normalized = re.sub(r'^[\W_]+|[\W_]+$', '', normalized)

        if len(normalized) < self.min_text_length:
            return ""

        return hashlib.md5(normalized.encode("utf-8")).hexdigest()[:12]

    def _compute_attr_hash(self, element) -> str:
        """Compute hash of key attributes."""
        attrs = {}
        for attr in self.KEY_ATTRS:
            val = element.get(attr)
            if val:
                if isinstance(val, list):
                    val = " ".join(sorted(val))
                attrs[attr] = str(val).strip()

        if not attrs:
            return ""

        # Sort for consistency
        attr_str = "|".join(f"{k}={v}" for k, v in sorted(attrs.items()))
        return hashlib.md5(attr_str.encode("utf-8")).hexdigest()[:12]

    def _compute_position_hash(self, element) -> str:
        """Compute hash based on element's position among siblings."""
        parent = element.parent
        if not parent or not hasattr(parent, "children"):
            return ""

        siblings = [c for c in parent.children if hasattr(c, "name") and c.name]
        if not siblings:
            return ""

        idx = siblings.index(element) if element in siblings else -1
        total = len(siblings)

        # Also consider the tag names of adjacent siblings
        prev_tag = siblings[idx - 1].name if idx > 0 else ""
        next_tag = siblings[idx + 1].name if idx < total - 1 else ""

        pos_str = f"idx={idx}/total={total}/prev={prev_tag}/next={next_tag}"
        return hashlib.md5(pos_str.encode("utf-8")).hexdigest()[:8]

    def _compute_structure_hash(self, element) -> str:
        """Compute hash of child element structure pattern.

        Captures the pattern of child tag names, ignoring content.
        This helps identify elements by their structural shape.
        """
        children = [c for c in element.children if hasattr(c, "name") and c.name]
        if not children:
            return ""

        # Build a structure signature: sequence of child tag names
        tags = [c.name.lower() for c in children]
        pattern = "+".join(tags)

        # Also count direct text nodes
        text_children = [c for c in element.children
                         if isinstance(c, str) and c.strip()]
        if text_children:
            pattern += f"+text({len(text_children)})"

        return hashlib.md5(pattern.encode("utf-8")).hexdigest()[:10]

    def _compute_confidence(self, fp: ElementFingerprint) -> float:
        """Compute confidence score for the fingerprint.

        Higher confidence means more dimensions have data,
        making the fingerprint more robust.
        """
        dimensions = [
            bool(fp.tag_path),
            bool(fp.text_hash),
            bool(fp.attr_hash),
            bool(fp.position_hash),
            bool(fp.structure_hash),
        ]
        filled = sum(dimensions)
        # Weight: text and attrs are most important
        weights = [0.15, 0.30, 0.30, 0.15, 0.10]
        score = sum(w * d for w, d in zip(weights, dimensions))
        return round(score, 3)

    def match(self, element, target_fp: ElementFingerprint,
              threshold: float = 0.4) -> tuple[bool, float]:
        """Try to match an element against a target fingerprint.

        Uses fuzzy matching across dimensions to handle page changes.

        Args:
            element: BeautifulSoup element to check.
            target_fp: Previously generated fingerprint to match against.
            threshold: Minimum similarity score (0.0-1.0) to consider a match.

        Returns:
            Tuple of (is_match, similarity_score).
        """
        candidate = self.generate(element)
        similarity = self._compute_similarity(candidate, target_fp)
        return similarity >= threshold, round(similarity, 3)

    def _compute_similarity(self, fp1: ElementFingerprint,
                            fp2: ElementFingerprint) -> float:
        """Compute similarity between two fingerprints across dimensions."""
        scores = []

        # Exact match dimensions
        if fp1.text_hash and fp2.text_hash:
            scores.append(1.0 if fp1.text_hash == fp2.text_hash else 0.0)
        if fp1.attr_hash and fp2.attr_hash:
            scores.append(1.0 if fp1.attr_hash == fp2.attr_hash else 0.0)
        if fp1.structure_hash and fp2.structure_hash:
            scores.append(1.0 if fp1.structure_hash == fp2.structure_hash else 0.0)
        if fp1.position_hash and fp2.position_hash:
            scores.append(1.0 if fp1.position_hash == fp2.position_hash else 0.0)

        # Fuzzy tag path comparison
        if fp1.tag_path and fp2.tag_path:
            path_sim = self._path_similarity(fp1.tag_path, fp2.tag_path)
            scores.append(path_sim)

        if not scores:
            return 0.0

        # Weighted average
        return sum(scores) / len(scores)

    def _path_similarity(self, path1: str, path2: str) -> float:
        """Compute similarity between two tag paths.

        Uses longest common subsequence of path segments.
        """
        segs1 = path1.split(" > ")
        segs2 = path2.split(" > ")

        if not segs1 or not segs2:
            return 0.0

        # LCS length
        m, n = len(segs1), len(segs2)
        dp = [[0] * (n + 1) for _ in range(m + 1)]
        for i in range(1, m + 1):
            for j in range(1, n + 1):
                if segs1[i - 1] == segs2[j - 1]:
                    dp[i][j] = dp[i - 1][j - 1] + 1
                else:
                    dp[i][j] = max(dp[i - 1][j], dp[i][j - 1])

        lcs_len = dp[m][n]
        max_len = max(m, n)
        return lcs_len / max_len if max_len > 0 else 0.0

    def find_best_match(self, elements: list, target_fp: ElementFingerprint,
                        threshold: float = 0.4) -> tuple[Optional[object], float]:
        """Find the best matching element from a list of candidates.

        Args:
            elements: List of BeautifulSoup elements to search.
            target_fp: Target fingerprint to match.
            threshold: Minimum similarity threshold.

        Returns:
            Tuple of (best_match_element, similarity_score) or (None, 0.0).
        """
        best_elem = None
        best_score = 0.0

        for elem in elements:
            is_match, score = self.match(elem, target_fp, threshold=0.0)
            if score > best_score:
                best_score = score
                best_elem = elem

        if best_score >= threshold:
            return best_elem, best_score
        return None, best_score

    def detect_structure_change(self, old_fps: list[ElementFingerprint],
                                new_fps: list[ElementFingerprint],
                                change_threshold: float = 0.3) -> dict:
        """Detect if page structure has changed between two snapshots.

        Args:
            old_fps: Fingerprints from previous page snapshot.
            new_fps: Fingerprints from current page snapshot.

        Returns:
            Dict with change analysis results.
        """
        if not old_fps or not new_fps:
            return {"changed": bool(not old_fps or not new_fps), "details": "empty fingerprints"}

        matched = 0
        unmatched_old = []
        unmatched_new = []

        old_hashes = {fp.combined_hash: fp for fp in old_fps}
        new_hashes = {fp.combined_hash: fp for fp in new_fps}

        for old_hash, old_fp in old_hashes.items():
            found = False
            for new_fp in new_fps:
                _, score = self._compute_similarity(old_fp, new_fp), 0
                # Use fuzzy matching
                is_match, score = self.match(
                    type('Elem', (), {
                        'name': 'div',
                        'get_text': lambda s: "",
                        'get': lambda s, k: None,
                        'parent': None,
                        'children': [],
                        'attrs': {}
                    })(),  # Placeholder - real usage requires actual elements
                    old_fp,
                    threshold=0.0
                )
                if score >= change_threshold:
                    found = True
                    break
            if not found:
                unmatched_old.append(old_hash)

        # Check for new elements
        matched_new = set()
        for new_hash in new_hashes:
            for old_hash in old_hashes:
                if new_hash == old_hash:
                    matched_new.add(new_hash)
                    break

        total = max(len(old_fps), len(new_fps))
        change_ratio = (total - len(matched_new)) / total if total > 0 else 0.0

        return {
            "changed": change_ratio > change_threshold,
            "change_ratio": round(change_ratio, 3),
            "total_old": len(old_fps),
            "total_new": len(new_fps),
            "matched": len(matched_new),
            "unmatched_old_count": len(unmatched_old),
            "severity": "high" if change_ratio > 0.6 else "medium" if change_ratio > 0.3 else "low",
        }

    def export_fingerprints(self, fingerprints: list[ElementFingerprint]) -> list[dict]:
        """Export fingerprints to serializable dict format."""
        return [
            {
                "label": fp.label,
                "tag_path": fp.tag_path,
                "text_hash": fp.text_hash,
                "attr_hash": fp.attr_hash,
                "position_hash": fp.position_hash,
                "structure_hash": fp.structure_hash,
                "combined_hash": fp.combined_hash,
                "confidence": fp.confidence,
            }
            for fp in fingerprints
        ]

    def import_fingerprints(self, data: list[dict]) -> list[ElementFingerprint]:
        """Import fingerprints from dict format."""
        fps = []
        for item in data:
            fp = ElementFingerprint(
                tag_path=item.get("tag_path", ""),
                text_hash=item.get("text_hash", ""),
                attr_hash=item.get("attr_hash", ""),
                position_hash=item.get("position_hash", ""),
                structure_hash=item.get("structure_hash", ""),
                combined_hash=item.get("combined_hash", ""),
                confidence=item.get("confidence", 0.0),
                label=item.get("label", ""),
            )
            self._fingerprint_cache[fp.combined_hash] = fp
            fps.append(fp)
        return fps
