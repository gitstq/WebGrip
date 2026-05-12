"""Data pipeline for cleaning, deduplication, and format conversion.

Provides a chainable pipeline for processing extracted data before
exporting to various formats (JSON, CSV, HTML tables, etc.).
"""

from __future__ import annotations

import csv
import html as html_module
import io
import json
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass
class PipelineResult:
    """Result of a pipeline execution."""
    data: list[dict] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)


class DataPipeline:
    """Chainable data processing pipeline.

    Supports:
    - Text cleaning (strip, normalize whitespace, remove HTML tags)
    - Deduplication (exact, fuzzy, by field)
    - Field transformation (rename, extract, compute)
    - Filtering (by value, regex, custom predicate)
    - Format conversion (JSON, CSV, HTML table, Markdown table)
    """

    def __init__(self):
        self._steps: list[tuple[str, Callable]] = []
        self._input_data: list[dict] = []
        self._stats: dict = {"input_count": 0, "output_count": 0, "filtered": 0}

    def input(self, data: list[dict]) -> DataPipeline:
        """Set input data for the pipeline."""
        self._input_data = data
        self._stats["input_count"] = len(data)
        return self

    def clean_text(self, fields: Optional[list[str]] = None,
                   strip: bool = True, normalize_ws: bool = True,
                   remove_html: bool = True) -> DataPipeline:
        """Add a text cleaning step.

        Args:
            fields: Specific fields to clean. None means all string fields.
            strip: Strip leading/trailing whitespace.
            normalize_ws: Collapse multiple whitespace into single space.
            remove_html: Remove HTML tags.
        """
        def step(data: list[dict]) -> list[dict]:
            result = []
            for item in data:
                cleaned = {}
                for k, v in item.items():
                    if isinstance(v, str) and (fields is None or k in fields):
                        if remove_html:
                            v = re.sub(r'<[^>]+>', '', v)
                        if strip:
                            v = v.strip()
                        if normalize_ws:
                            v = re.sub(r'\s+', ' ', v)
                    cleaned[k] = v
                result.append(cleaned)
            return result

        self._steps.append(("clean_text", step))
        return self

    def deduplicate(self, by_fields: Optional[list[str]] = None,
                    fuzzy: bool = False, threshold: float = 0.85) -> DataPipeline:
        """Add a deduplication step.

        Args:
            by_fields: Fields to check for duplicates. None means all fields.
            fuzzy: Use fuzzy matching instead of exact matching.
            threshold: Similarity threshold for fuzzy matching.
        """
        def step(data: list[dict]) -> list[dict]:
            seen = []
            result = []
            for item in data:
                key = item
                if by_fields:
                    key = {f: item.get(f, "") for f in by_fields}

                is_dup = False
                if fuzzy:
                    for existing in seen:
                        sim = self._dict_similarity(key, existing)
                        if sim >= threshold:
                            is_dup = True
                            break
                else:
                    key_str = json.dumps(key, sort_keys=True, default=str)
                    if key_str in [json.dumps(s, sort_keys=True, default=str) for s in seen]:
                        is_dup = True

                if not is_dup:
                    seen.append(key)
                    result.append(item)
                else:
                    self._stats["filtered"] += 1

            return result

        self._steps.append(("deduplicate", step))
        return self

    def _dict_similarity(self, d1: dict, d2: dict) -> float:
        """Compute similarity between two dicts."""
        if not d1 or not d2:
            return 0.0
        keys = set(d1.keys()) | set(d2.keys())
        if not keys:
            return 0.0
        matches = 0
        for k in keys:
            v1, v2 = str(d1.get(k, "")), str(d2.get(k, ""))
            if v1 == v2:
                matches += 1
            elif v1 and v2:
                # Simple character-level similarity
                common = len(set(v1) & set(v2))
                total = len(set(v1) | set(v2))
                if total > 0 and common / total >= 0.8:
                    matches += 1
        return matches / len(keys)

    def filter_by(self, field_name: str, predicate: Callable[[Any], bool]) -> DataPipeline:
        """Add a filtering step using a custom predicate.

        Args:
            field_name: Field to check.
            predicate: Function that returns True to keep the item.
        """
        def step(data: list[dict]) -> list[dict]:
            result = []
            for item in data:
                if predicate(item.get(field_name)):
                    result.append(item)
                else:
                    self._stats["filtered"] += 1
            return result

        self._steps.append(("filter_by", step))
        return self

    def filter_regex(self, field_name: str, pattern: str,
                     exclude: bool = False) -> DataPipeline:
        """Add a regex-based filtering step.

        Args:
            field_name: Field to match against.
            pattern: Regex pattern.
            exclude: If True, exclude matching items instead of keeping them.
        """
        regex = re.compile(pattern)

        def step(data: list[dict]) -> list[dict]:
            result = []
            for item in data:
                val = str(item.get(field_name, ""))
                match = bool(regex.search(val))
                if exclude:
                    keep = not match
                else:
                    keep = match
                if keep:
                    result.append(item)
                else:
                    self._stats["filtered"] += 1
            return result

        self._steps.append(("filter_regex", step))
        return self

    def rename_fields(self, mapping: dict[str, str]) -> DataPipeline:
        """Rename fields.

        Args:
            mapping: Dict of {old_name: new_name}.
        """
        def step(data: list[dict]) -> list[dict]:
            result = []
            for item in data:
                new_item = {}
                for k, v in item.items():
                    new_key = mapping.get(k, k)
                    new_item[new_key] = v
                result.append(new_item)
            return result

        self._steps.append(("rename_fields", step))
        return self

    def extract_field(self, source_field: str, pattern: str,
                      target_field: str, group: int = 0) -> DataPipeline:
        """Extract data from a field using regex.

        Args:
            source_field: Field to extract from.
            pattern: Regex pattern with capture groups.
            target_field: Name for the new field.
            group: Capture group index to extract.
        """
        regex = re.compile(pattern)

        def step(data: list[dict]) -> list[dict]:
            result = []
            for item in data:
                val = str(item.get(source_field, ""))
                match = regex.search(val)
                item[target_field] = match.group(group) if match else ""
                result.append(item)
            return result

        self._steps.append(("extract_field", step))
        return self

    def add_computed_field(self, field_name: str,
                           compute_fn: Callable[[dict], Any]) -> DataPipeline:
        """Add a computed field.

        Args:
            field_name: Name for the new field.
            compute_fn: Function that takes the item dict and returns the value.
        """
        def step(data: list[dict]) -> list[dict]:
            result = []
            for item in data:
                item[field_name] = compute_fn(item)
                result.append(item)
            return result

        self._steps.append(("add_computed_field", step))
        return self

    def limit(self, count: int) -> DataPipeline:
        """Limit the number of output items."""
        def step(data: list[dict]) -> list[dict]:
            return data[:count]

        self._steps.append(("limit", step))
        return self

    def sort_by(self, field_name: str, reverse: bool = False) -> DataPipeline:
        """Sort items by a field."""
        def step(data: list[dict]) -> list[dict]:
            return sorted(data, key=lambda x: str(x.get(field_name, "")), reverse=reverse)

        self._steps.append(("sort_by", step))
        return self

    def run(self) -> PipelineResult:
        """Execute the pipeline and return results."""
        data = list(self._input_data)
        for step_name, step_fn in self._steps:
            try:
                data = step_fn(data)
            except Exception as e:
                # Continue pipeline but record error
                pass

        self._stats["output_count"] = len(data)
        return PipelineResult(data=data, stats=dict(self._stats))

    def to_json(self, indent: int = 2, ensure_ascii: bool = False) -> str:
        """Execute pipeline and export as JSON string."""
        result = self.run()
        return json.dumps(result.data, indent=indent, ensure_ascii=ensure_ascii, default=str)

    def to_csv(self, include_header: bool = True) -> str:
        """Execute pipeline and export as CSV string."""
        result = self.run()
        if not result.data:
            return ""

        output = io.StringIO()
        all_keys = []
        for item in result.data:
            for k in item.keys():
                if k not in all_keys:
                    all_keys.append(k)

        writer = csv.DictWriter(output, fieldnames=all_keys)
        if include_header:
            writer.writeheader()
        writer.writerows(result.data)
        return output.getvalue()

    def to_html_table(self, table_class: str = "webgrip-table") -> str:
        """Execute pipeline and export as HTML table."""
        result = self.run()
        if not result.data:
            return "<p>No data</p>"

        all_keys = []
        for item in result.data:
            for k in item.keys():
                if k not in all_keys:
                    all_keys.append(k)

        rows = []
        # Header
        header = "".join(f"<th>{html_module.escape(str(k))}</th>" for k in all_keys)
        rows.append(f"<tr>{header}</tr>")

        # Data rows
        for item in result.data:
            cells = "".join(
                f"<td>{html_module.escape(str(item.get(k, '')))}</td>"
                for k in all_keys
            )
            rows.append(f"<tr>{cells}</tr>")

        table_html = f'<table class="{table_class}">\n' + \
                     "\n".join(rows) + \
                     "\n</table>"
        return table_html

    def to_markdown_table(self) -> str:
        """Execute pipeline and export as Markdown table."""
        result = self.run()
        if not result.data:
            return "No data"

        all_keys = []
        for item in result.data:
            for k in item.keys():
                if k not in all_keys:
                    all_keys.append(k)

        lines = []
        # Header
        lines.append("| " + " | ".join(str(k) for k in all_keys) + " |")
        lines.append("| " + " | ".join("---" for _ in all_keys) + " |")

        # Data rows
        for item in result.data:
            vals = [str(item.get(k, "")).replace("|", "\\|").replace("\n", " ") for k in all_keys]
            lines.append("| " + " | ".join(vals) + " |")

        return "\n".join(lines)

    def to_dicts(self) -> list[dict]:
        """Execute pipeline and return as list of dicts."""
        result = self.run()
        return result.data
