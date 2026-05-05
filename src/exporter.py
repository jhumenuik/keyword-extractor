"""
Export functionality for keyword data.

Implements DataFrame building and CSV/JSON export per Constitution Principle IV.
"""

import json
import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

logger = logging.getLogger(__name__)


# Required columns in exact order
COLUMNS = [
    "Source URL",
    "Keyword Idea",
    "Avg Monthly Searches",
    "Competition",
    "Low Top of Page Bid",
    "High Top of Page Bid",
]


@dataclass
class KeywordRecord:
    """
    Record for export to CSV.

    Maps internal field names to display column names.
    """

    source_url: str
    keyword: str
    avg_monthly_searches: int
    competition: str
    low_bid: float
    high_bid: float

    def to_dict(self) -> dict[str, str | int | float]:
        """
        Convert to dict with display column names.

        Returns:
            Dict with column names as keys
        """
        return {
            "Source URL": self.source_url,
            "Keyword Idea": self.keyword,
            "Avg Monthly Searches": self.avg_monthly_searches,
            "Competition": self.competition,
            "Low Top of Page Bid": self.low_bid,
            "High Top of Page Bid": self.high_bid,
        }


def build_dataframe(records: list[KeywordRecord]) -> pd.DataFrame:
    """
    Build DataFrame from keyword records.

    Args:
        records: List of KeywordRecord instances

    Returns:
        DataFrame with proper columns and types
    """
    if not records:
        # Return empty DataFrame with correct columns
        return pd.DataFrame(columns=COLUMNS)

    # Convert records to dicts
    data = [record.to_dict() for record in records]

    # Create DataFrame with explicit column order
    df = pd.DataFrame(data, columns=COLUMNS)

    return df


def sort_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Sort DataFrame by Source URL ascending, then Avg Monthly Searches descending.

    Args:
        df: DataFrame to sort

    Returns:
        Sorted DataFrame
    """
    return df.sort_values(
        by=["Source URL", "Avg Monthly Searches"],
        ascending=[True, False],
    ).reset_index(drop=True)


def sort_records(records: list[KeywordRecord]) -> list[KeywordRecord]:
    """
    Sort records by Source URL ascending, then Avg Monthly Searches descending.

    Args:
        records: List of KeywordRecord instances

    Returns:
        Sorted list of KeywordRecord instances
    """
    return sorted(
        records,
        key=lambda record: (record.source_url, -record.avg_monthly_searches),
    )


def export_to_csv(df: pd.DataFrame, output_path: str) -> None:
    """
    Export DataFrame to CSV file with UTF-8 encoding.

    Args:
        df: DataFrame to export
        output_path: Path to output CSV file
    """
    # Ensure parent directory exists
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    # Export with UTF-8 encoding and header
    df.to_csv(
        output_path,
        index=False,
        encoding="utf-8",
    )

    logger.info(f"Exported {len(df)} records to {output_path}")


def export_to_json(records: list[KeywordRecord], output_path: str) -> None:
    """
    Export keyword records to JSON file with UTF-8 encoding.

    Args:
        records: List of KeywordRecord instances
        output_path: Path to output JSON file
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    payload = [record.to_dict() for record in records]
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    logger.info(f"Exported {len(records)} records to {output_path}")


def export_records(records: list[KeywordRecord], output_path: str) -> None:
    """
    Export records to CSV or JSON based on file extension.

    Args:
        records: List of KeywordRecord instances
        output_path: Path to output file
    """
    suffix = Path(output_path).suffix.lower()
    if suffix == ".json":
        export_to_json(sort_records(records), output_path)
        return

    df = build_dataframe(records)
    sorted_df = sort_dataframe(df)
    export_to_csv(sorted_df, output_path)
