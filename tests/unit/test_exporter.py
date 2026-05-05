"""Unit tests for the exporter module."""

import tempfile
from pathlib import Path

import pandas as pd

from src.exporter import (
    COLUMNS,
    KeywordRecord,
    build_dataframe,
    export_to_csv,
    sort_dataframe,
)


class TestKeywordRecord:
    """Tests for KeywordRecord dataclass."""

    def test_create_record(self):
        """Should create a record with all fields."""
        record = KeywordRecord(
            source_url="https://example.com/page",
            keyword="test keyword",
            avg_monthly_searches=1000,
            competition="MEDIUM",
            low_bid=0.50,
            high_bid=1.25,
        )

        assert record.source_url == "https://example.com/page"
        assert record.keyword == "test keyword"
        assert record.avg_monthly_searches == 1000
        assert record.competition == "MEDIUM"
        assert record.low_bid == 0.50
        assert record.high_bid == 1.25

    def test_to_dict(self):
        """Should convert to dict with correct column names."""
        record = KeywordRecord(
            source_url="https://example.com/page",
            keyword="test keyword",
            avg_monthly_searches=1000,
            competition="MEDIUM",
            low_bid=0.50,
            high_bid=1.25,
        )

        d = record.to_dict()

        assert d["Source URL"] == "https://example.com/page"
        assert d["Keyword Idea"] == "test keyword"
        assert d["Avg Monthly Searches"] == 1000
        assert d["Competition"] == "MEDIUM"
        assert d["Low Top of Page Bid"] == 0.50
        assert d["High Top of Page Bid"] == 1.25


class TestBuildDataframe:
    """Tests for build_dataframe function."""

    def test_empty_records(self):
        """Should handle empty record list."""
        df = build_dataframe([])

        assert len(df) == 0
        assert list(df.columns) == COLUMNS

    def test_single_record(self):
        """Should build DataFrame from single record."""
        records = [
            KeywordRecord(
                source_url="https://example.com",
                keyword="test",
                avg_monthly_searches=100,
                competition="LOW",
                low_bid=0.10,
                high_bid=0.50,
            )
        ]

        df = build_dataframe(records)

        assert len(df) == 1
        assert df.iloc[0]["Source URL"] == "https://example.com"
        assert df.iloc[0]["Keyword Idea"] == "test"

    def test_multiple_records(self):
        """Should build DataFrame from multiple records."""
        records = [
            KeywordRecord("https://example.com", "kw1", 100, "LOW", 0.1, 0.5),
            KeywordRecord("https://example.com", "kw2", 200, "HIGH", 0.2, 0.6),
            KeywordRecord("https://example.com/page", "kw3", 50, "MEDIUM", 0.3, 0.7),
        ]

        df = build_dataframe(records)

        assert len(df) == 3
        assert list(df.columns) == COLUMNS

    def test_column_order(self):
        """Columns should be in exact required order."""
        records = [KeywordRecord("https://example.com", "kw", 100, "LOW", 0.1, 0.5)]

        df = build_dataframe(records)

        expected_columns = [
            "Source URL",
            "Keyword Idea",
            "Avg Monthly Searches",
            "Competition",
            "Low Top of Page Bid",
            "High Top of Page Bid",
        ]
        assert list(df.columns) == expected_columns

    def test_missing_values_numeric(self):
        """Missing numeric values should be 0."""
        records = [KeywordRecord("https://example.com", "kw", 0, "UNKNOWN", 0.0, 0.0)]

        df = build_dataframe(records)

        assert df.iloc[0]["Avg Monthly Searches"] == 0
        assert df.iloc[0]["Low Top of Page Bid"] == 0.0
        assert df.iloc[0]["High Top of Page Bid"] == 0.0


class TestSortDataframe:
    """Tests for sort_dataframe function."""

    def test_sort_by_url_then_searches(self):
        """Should sort by Source URL asc, then Avg Monthly Searches desc."""
        records = [
            KeywordRecord("https://example.com/b", "kw1", 100, "LOW", 0.1, 0.5),
            KeywordRecord("https://example.com/a", "kw2", 50, "LOW", 0.1, 0.5),
            KeywordRecord("https://example.com/a", "kw3", 200, "LOW", 0.1, 0.5),
            KeywordRecord("https://example.com/b", "kw4", 300, "LOW", 0.1, 0.5),
        ]

        df = build_dataframe(records)
        sorted_df = sort_dataframe(df)

        # First should be /a with highest searches (200)
        assert sorted_df.iloc[0]["Source URL"] == "https://example.com/a"
        assert sorted_df.iloc[0]["Avg Monthly Searches"] == 200

        # Second should be /a with lower searches (50)
        assert sorted_df.iloc[1]["Source URL"] == "https://example.com/a"
        assert sorted_df.iloc[1]["Avg Monthly Searches"] == 50

        # Third should be /b with highest searches (300)
        assert sorted_df.iloc[2]["Source URL"] == "https://example.com/b"
        assert sorted_df.iloc[2]["Avg Monthly Searches"] == 300

        # Fourth should be /b with lower searches (100)
        assert sorted_df.iloc[3]["Source URL"] == "https://example.com/b"
        assert sorted_df.iloc[3]["Avg Monthly Searches"] == 100


class TestExportToCsv:
    """Tests for export_to_csv function."""

    def test_export_creates_file(self):
        """Should create CSV file."""
        records = [KeywordRecord("https://example.com", "kw", 100, "LOW", 0.1, 0.5)]
        df = build_dataframe(records)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"
            export_to_csv(df, str(output_path))

            assert output_path.exists()

    def test_export_utf8_encoding(self):
        """Should export with UTF-8 encoding."""
        records = [
            KeywordRecord("https://example.com", "keyword with émojis 🎉", 100, "LOW", 0.1, 0.5)
        ]
        df = build_dataframe(records)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"
            export_to_csv(df, str(output_path))

            content = output_path.read_text(encoding="utf-8")
            assert "émojis" in content
            assert "🎉" in content

    def test_export_has_header(self):
        """Should include header row."""
        records = [KeywordRecord("https://example.com", "kw", 100, "LOW", 0.1, 0.5)]
        df = build_dataframe(records)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"
            export_to_csv(df, str(output_path))

            lines = output_path.read_text(encoding="utf-8").strip().split("\n")
            header = lines[0]

            assert "Source URL" in header
            assert "Keyword Idea" in header
            assert "Avg Monthly Searches" in header

    def test_export_roundtrip(self):
        """Should be readable by pandas."""
        records = [
            KeywordRecord("https://example.com", "kw1", 100, "LOW", 0.1, 0.5),
            KeywordRecord("https://example.com/page", "kw2", 200, "HIGH", 0.2, 0.6),
        ]
        df = build_dataframe(records)
        sorted_df = sort_dataframe(df)

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "output.csv"
            export_to_csv(sorted_df, str(output_path))

            # Read back and verify
            read_df = pd.read_csv(output_path)

            assert len(read_df) == 2
            assert list(read_df.columns) == COLUMNS
