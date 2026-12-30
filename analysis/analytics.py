"""
analysis.analytics
==================

Analytics computed from **real** route-history records.

Every figure is derived from the stored records at call time — nothing is
hardcoded. The module returns Pandas DataFrames so the UI can render them with
Plotly and the results can be unit-tested directly.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import pandas as pd

from services.route_history import RouteHistory


class HistoryAnalytics:
    """KPIs and chart datasets built from route history."""

    def __init__(self, history: RouteHistory) -> None:
        self.history = history

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _frame(self, records: Optional[List[Any]] = None) -> pd.DataFrame:
        source = records if records is not None else self.history.store.all()
        if not source:
            return pd.DataFrame()
        return pd.DataFrame([record.to_dict() for record in source])

    @staticmethod
    def _safe_mode(series: pd.Series) -> Optional[str]:
        if series.empty:
            return None
        return str(series.value_counts().idxmax())

    # ------------------------------------------------------------------
    # KPIs
    # ------------------------------------------------------------------
    def kpis(self, records: Optional[List[Any]] = None) -> Dict[str, Any]:
        """Return the six headline KPIs (``None`` when there is no data)."""
        frame = self._frame(records)
        if frame.empty:
            return {
                "total_searches": 0,
                "most_used_algorithm": None,
                "avg_execution_time": None,
                "avg_route_cost": None,
                "most_popular_destination": None,
                "most_popular_source": None,
            }

        found = frame[frame["found"] == True]  # noqa: E712
        avg_cost = float(found["total_cost"].mean()) if not found.empty else None
        return {
            "total_searches": int(len(frame)),
            "most_used_algorithm": self._safe_mode(frame["algorithm"]),
            "avg_execution_time": float(frame["execution_time_ms"].mean()),
            "avg_route_cost": avg_cost,
            "most_popular_destination": self._safe_mode(frame["destination_name"]),
            "most_popular_source": self._safe_mode(frame["source_name"]),
        }

    # ------------------------------------------------------------------
    # Chart datasets
    # ------------------------------------------------------------------
    def algorithm_usage(self, records=None) -> pd.DataFrame:
        """Counts per algorithm (chart 1)."""
        frame = self._frame(records)
        if frame.empty:
            return pd.DataFrame(columns=["algorithm", "count"])
        counts = (
            frame["algorithm"]
            .value_counts()
            .rename_axis("algorithm")
            .reset_index(name="count")
        )
        return counts

    def searches_over_time(self, records=None) -> pd.DataFrame:
        """Daily search counts (chart 2)."""
        frame = self._frame(records)
        if frame.empty:
            return pd.DataFrame(columns=["date", "count"])
        dates = frame["timestamp"].astype(str).str[:10]
        counts = dates.value_counts().rename_axis("date").reset_index(name="count")
        return counts.sort_values("date").reset_index(drop=True)

    def top_destinations(self, records=None, limit: int = 5) -> pd.DataFrame:
        """Most popular destinations (chart 3)."""
        return self._top_location("destination_name", limit, records)

    def top_sources(self, records=None, limit: int = 5) -> pd.DataFrame:
        """Most popular starting locations (chart 4)."""
        return self._top_location("source_name", limit, records)

    def _top_location(self, column: str, limit: int, records) -> pd.DataFrame:
        frame = self._frame(records)
        if frame.empty:
            return pd.DataFrame(columns=[column, "count"])
        counts = (
            frame[column].value_counts().rename_axis(column).reset_index(name="count")
        )
        return counts.head(limit).reset_index(drop=True)

    def avg_time_by_algorithm(self, records=None) -> pd.DataFrame:
        """Mean execution time per algorithm (chart 5)."""
        frame = self._frame(records)
        if frame.empty:
            return pd.DataFrame(columns=["algorithm", "avg_time_ms"])
        grouped = (
            frame.groupby("algorithm")["execution_time_ms"]
            .mean()
            .rename("avg_time_ms")
            .reset_index()
            .sort_values("avg_time_ms", ascending=False)
            .reset_index(drop=True)
        )
        return grouped

    def avg_cost_by_algorithm(self, records=None) -> pd.DataFrame:
        """Mean route cost per algorithm over found routes (chart 6)."""
        frame = self._frame(records)
        if frame.empty:
            return pd.DataFrame(columns=["algorithm", "avg_cost"])
        found = frame[frame["found"] == True]  # noqa: E712
        if found.empty:
            return pd.DataFrame(columns=["algorithm", "avg_cost"])
        grouped = (
            found.groupby("algorithm")["total_cost"]
            .mean()
            .rename("avg_cost")
            .reset_index()
            .sort_values("avg_cost", ascending=False)
            .reset_index(drop=True)
        )
        return grouped

    def search_frequency(self, records=None) -> pd.DataFrame:
        """Search frequency by hour of day, 0-23 (chart 7)."""
        frame = self._frame(records)
        if frame.empty:
            return pd.DataFrame({"hour": range(24), "count": 0})
        hours = pd.to_datetime(frame["timestamp"], utc=True).dt.hour
        counts = hours.value_counts().rename_axis("hour").reset_index(name="count")
        full = pd.DataFrame({"hour": range(24)})
        merged = full.merge(counts, on="hour", how="left").fillna(0)
        merged["count"] = merged["count"].astype(int)
        return merged
