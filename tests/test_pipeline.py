"""Tests for the data pipeline."""

import pytest
import json
from webgrip.pipeline import DataPipeline


class TestDataPipeline:
    """Tests for DataPipeline."""

    def setup_method(self):
        self.sample_data = [
            {"name": "Alice", "age": "30", "city": "New York"},
            {"name": "Bob", "age": "25", "city": "London"},
            {"name": "Charlie", "age": "35", "city": "Paris"},
            {"name": "alice", "age": "30", "city": "new york"},
        ]

    def test_clean_text(self):
        """Test text cleaning."""
        data = [
            {"text": "  Hello   World  ", "html": "<b>Bold</b> text"},
        ]
        result = DataPipeline().input(data).clean_text().run()

        assert result.data[0]["text"] == "Hello World"
        assert result.data[0]["html"] == "Bold text"

    def test_deduplicate_exact(self):
        """Test exact deduplication."""
        data = [
            {"name": "Alice", "age": "30"},
            {"name": "Alice", "age": "30"},
            {"name": "Bob", "age": "25"},
        ]
        result = DataPipeline().input(data).deduplicate().run()

        assert len(result.data) == 2
        assert result.stats["filtered"] == 1

    def test_deduplicate_by_field(self):
        """Test deduplication by specific field."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .deduplicate(by_fields=["name"])
                  .run())

        # "Alice" and "alice" are different in exact match
        assert len(result.data) == 4

    def test_filter_by(self):
        """Test filtering by field value."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .filter_by("age", lambda x: int(x) >= 30)
                  .run())

        assert len(result.data) == 3  # Alice(30), Charlie(35), alice(30)

    def test_filter_regex(self):
        """Test regex filtering."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .filter_regex("city", "New|London")
                  .run())

        assert len(result.data) == 2

    def test_filter_regex_exclude(self):
        """Test regex exclusion filtering."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .filter_regex("name", "^Alice$", exclude=True)
                  .run())

        assert len(result.data) == 3  # Bob, Charlie, alice

    def test_rename_fields(self):
        """Test field renaming."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .rename_fields({"name": "full_name", "city": "location"})
                  .run())

        assert "full_name" in result.data[0]
        assert "location" in result.data[0]
        assert "name" not in result.data[0]

    def test_extract_field(self):
        """Test field extraction with regex."""
        data = [{"text": "Price: $29.99 USD"}]
        result = (DataPipeline()
                  .input(data)
                  .extract_field("text", r"\$(\d+\.\d+)", "price", group=1)
                  .run())

        assert result.data[0]["price"] == "29.99"

    def test_add_computed_field(self):
        """Test computed field addition."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .add_computed_field("is_senior", lambda x: int(x.get("age", 0)) >= 30)
                  .run())

        assert result.data[0]["is_senior"] is True
        assert result.data[1]["is_senior"] is False

    def test_limit(self):
        """Test result limiting."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .limit(2)
                  .run())

        assert len(result.data) == 2

    def test_sort_by(self):
        """Test sorting."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .sort_by("age")
                  .run())

        ages = [int(item["age"]) for item in result.data]
        assert ages == sorted(ages)

    def test_sort_by_reverse(self):
        """Test reverse sorting."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .sort_by("age", reverse=True)
                  .run())

        ages = [int(item["age"]) for item in result.data]
        assert ages == sorted(ages, reverse=True)

    def test_chained_pipeline(self):
        """Test chained pipeline operations."""
        result = (DataPipeline()
                  .input(self.sample_data)
                  .clean_text()
                  .filter_by("age", lambda x: int(x) >= 25)
                  .sort_by("name")
                  .limit(3)
                  .run())

        assert len(result.data) == 3
        assert result.stats["input_count"] == 4

    def test_to_json(self):
        """Test JSON export."""
        pipeline = DataPipeline().input(self.sample_data[:1])
        json_str = pipeline.to_json()

        parsed = json.loads(json_str)
        assert isinstance(parsed, list)
        assert len(parsed) == 1

    def test_to_csv(self):
        """Test CSV export."""
        pipeline = DataPipeline().input(self.sample_data[:2])
        csv_str = pipeline.to_csv()

        lines = csv_str.strip().split("\n")
        assert len(lines) == 3  # header + 2 data rows

    def test_to_markdown_table(self):
        """Test Markdown table export."""
        pipeline = DataPipeline().input(self.sample_data[:1])
        md_str = pipeline.to_markdown_table()

        assert "|" in md_str
        assert "---" in md_str

    def test_to_html_table(self):
        """Test HTML table export."""
        pipeline = DataPipeline().input(self.sample_data[:1])
        html_str = pipeline.to_html_table()

        assert "<table" in html_str
        assert "<tr>" in html_str
        assert "<th>" in html_str

    def test_empty_input(self):
        """Test pipeline with empty input."""
        result = DataPipeline().input([]).clean_text().run()

        assert result.data == []
        assert result.stats["input_count"] == 0

    def test_to_dicts(self):
        """Test dict list output."""
        result_data = DataPipeline().input(self.sample_data).to_dicts()

        assert len(result_data) == 4
        assert isinstance(result_data[0], dict)
