"""Validated, bounded, read-only tools for CSV analysis."""

from __future__ import annotations

import json
import math
import threading
from typing import Any, Literal

import pandas as pd
from langchain_core.tools import BaseTool, tool

MAX_PREVIEW_ROWS = 20
MAX_GROUPS = 100
MAX_CHART_ROWS = 100
MAX_PROFILE_COLUMNS = 20
MAX_VALUE_LENGTH = 160
ALLOWED_AGGREGATIONS = {"count", "sum", "mean", "min", "max"}
ALLOWED_CHART_TYPES = {"bar", "line", "scatter", "histogram"}
NumericOperator = Literal["gt", "gte", "lt", "lte", "eq", "ne", "between"]


class ToolCallLimitExceeded(RuntimeError):
    """Raised when a turn attempts more analysis calls than its budget."""


def _json_safe(value: Any) -> Any:
    if value is None or value is pd.NA or value is pd.NaT:
        return None
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if hasattr(value, "item"):
        return _json_safe(value.item())
    if isinstance(value, str):
        return value[:MAX_VALUE_LENGTH]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if pd.isna(value):
        return None
    return value


def _serialize(payload: dict[str, Any]) -> str:
    return json.dumps(_json_safe(payload), ensure_ascii=False, default=str)


def build_analysis_tools(
    dataframe: pd.DataFrame, max_tool_calls: int = 6
) -> list[BaseTool]:
    """Create tools that can inspect only the supplied in-memory dataframe."""
    columns = [str(column) for column in dataframe.columns]
    call_lock = threading.Lock()
    calls_made = 0

    def consume_call() -> None:
        nonlocal calls_made
        with call_lock:
            calls_made += 1
            if calls_made > max_tool_calls:
                raise ToolCallLimitExceeded(
                    f"Analysis is limited to {max_tool_calls} tool calls per turn."
                )

    def unknown_column(column: str) -> str | None:
        if column not in dataframe.columns:
            return _serialize(
                {
                    "error": f"Unknown column: {column}",
                    "available_columns": columns[:MAX_PROFILE_COLUMNS],
                    "omitted_column_count": max(0, len(columns) - MAX_PROFILE_COLUMNS),
                }
            )
        return None

    @tool
    def profile_dataset() -> str:
        """Report dataset columns, types, missing counts, and numeric summaries."""
        consume_call()
        profiles = []
        for column in dataframe.columns[:MAX_PROFILE_COLUMNS]:
            series = dataframe[column]
            profile: dict[str, Any] = {
                "column": str(column),
                "dtype": str(series.dtype),
                "missing": int(series.isna().sum()),
            }
            if pd.api.types.is_numeric_dtype(series):
                summary = series.describe()
                profile["numeric_summary"] = {
                    key: _json_safe(summary.get(key))
                    for key in ("count", "mean", "std", "min", "25%", "50%", "75%", "max")
                }
            profiles.append(profile)
        return _serialize(
            {
                "row_count": len(dataframe),
                "column_count": len(dataframe.columns),
                "columns": profiles,
                "omitted_column_count": max(
                    0, len(dataframe.columns) - MAX_PROFILE_COLUMNS
                ),
            }
        )

    @tool
    def preview_rows(
        limit: int = 10,
        filter_column: str | None = None,
        filter_value: str | None = None,
    ) -> str:
        """Return at most 20 rows, optionally matching an exact column value."""
        consume_call()
        if not 1 <= limit <= MAX_PREVIEW_ROWS:
            return _serialize(
                {"error": f"limit must be between 1 and {MAX_PREVIEW_ROWS}."}
            )
        if (filter_column is None) != (filter_value is None):
            return _serialize(
                {"error": "Provide both filter_column and filter_value, or neither."}
            )

        selected = dataframe
        if filter_column is not None:
            error = unknown_column(filter_column)
            if error:
                return error
            selected = dataframe[
                dataframe[filter_column].astype("string").eq(filter_value).fillna(False)
            ]

        visible_columns = list(selected.columns[:MAX_PROFILE_COLUMNS])
        rows = selected.loc[:, visible_columns].head(limit).to_dict(orient="records")
        return _serialize(
            {
                "row_count": len(selected),
                "rows": rows,
                "omitted_column_count": max(
                    0, len(selected.columns) - MAX_PROFILE_COLUMNS
                ),
            }
        )

    @tool
    def filter_numeric_rows(
        column: str,
        operator: NumericOperator,
        value: float,
        upper_value: float | None = None,
        limit: int = 10,
    ) -> str:
        """Filter numeric rows with one comparison or one inclusive range.

        Use gt, gte, lt, lte, eq, or ne for single-value comparisons. Use between
        with value as the lower bound and upper_value as the inclusive upper bound.
        Returns the total matching row count and at most 20 matching rows.
        """
        consume_call()
        if not 1 <= limit <= MAX_PREVIEW_ROWS:
            return _serialize(
                {"error": f"limit must be between 1 and {MAX_PREVIEW_ROWS}."}
            )
        error = unknown_column(column)
        if error:
            return error
        if not pd.api.types.is_numeric_dtype(dataframe[column]) or pd.api.types.is_bool_dtype(
            dataframe[column]
        ):
            return _serialize(
                {"error": f"Numeric comparisons require a numeric column; {column} is not numeric."}
            )
        if not math.isfinite(value):
            return _serialize({"error": "value must be a finite number."})
        if operator == "between":
            if upper_value is None:
                return _serialize(
                    {"error": "upper_value is required for a between comparison."}
                )
            if not math.isfinite(upper_value):
                return _serialize({"error": "upper_value must be a finite number."})
            if value > upper_value:
                return _serialize(
                    {"error": "value must be less than or equal to upper_value."}
                )
            matches = (
                dataframe[column].ge(value) & dataframe[column].le(upper_value)
            ).fillna(False)
        else:
            if upper_value is not None:
                return _serialize(
                    {"error": "upper_value is only valid for a between comparison."}
                )
            comparison_methods = {
                "gt": dataframe[column].gt,
                "gte": dataframe[column].ge,
                "lt": dataframe[column].lt,
                "lte": dataframe[column].le,
                "eq": dataframe[column].eq,
                "ne": dataframe[column].ne,
            }
            matches = comparison_methods[operator](value).fillna(False)

        selected = dataframe.loc[matches]
        visible_columns = list(selected.columns[:MAX_PROFILE_COLUMNS])
        rows = selected.loc[:, visible_columns].head(limit).to_dict(orient="records")
        matched_count = int(matches.sum())
        return _serialize(
            {
                "column": column,
                "operator": operator,
                "value": value,
                "upper_value": upper_value,
                "matched_count": matched_count,
                "rows": rows,
                "truncated": matched_count > limit,
                "omitted_column_count": max(
                    0, len(selected.columns) - MAX_PROFILE_COLUMNS
                ),
            }
        )

    @tool
    def aggregate_data(
        operation: str,
        column: str | None = None,
        group_by: str | None = None,
    ) -> str:
        """Calculate count, sum, mean, min, or max, optionally grouped by a column."""
        consume_call()
        if operation not in ALLOWED_AGGREGATIONS:
            return _serialize(
                {
                    "error": "operation must be one of count, sum, mean, min, or max."
                }
            )
        if operation == "count" and column is None:
            if group_by is None:
                return _serialize({"operation": "count", "value": len(dataframe)})
            error = unknown_column(group_by)
            if error:
                return error
            counts = dataframe.groupby(group_by, dropna=False).size().head(MAX_GROUPS)
            return _serialize(
                {
                    "operation": "count",
                    "group_by": group_by,
                    "groups": [
                        {"group": key, "value": value}
                        for key, value in counts.items()
                    ],
                    "truncated": dataframe[group_by].nunique(dropna=False) > MAX_GROUPS,
                }
            )
        if column is None:
            return _serialize({"error": "column is required for this aggregation."})
        error = unknown_column(column)
        if error:
            return error
        if operation != "count" and not pd.api.types.is_numeric_dtype(dataframe[column]):
            return _serialize(
                {"error": f"{operation} requires a numeric column; {column} is not numeric."}
            )
        if group_by is not None:
            error = unknown_column(group_by)
            if error:
                return error
            grouped = dataframe.groupby(group_by, dropna=False)[column]
            values = getattr(grouped, operation)().head(MAX_GROUPS)
            return _serialize(
                {
                    "operation": operation,
                    "column": column,
                    "group_by": group_by,
                    "groups": [
                        {"group": key, "value": value}
                        for key, value in values.items()
                    ],
                    "truncated": dataframe[group_by].nunique(dropna=False) > MAX_GROUPS,
                }
            )
        series = dataframe[column]
        value = series.count() if operation == "count" else getattr(series, operation)()
        return _serialize(
            {"operation": operation, "column": column, "value": value}
        )

    @tool
    def prepare_chart(
        chart_type: str,
        x: str,
        y: str | None = None,
    ) -> str:
        """Prepare validated chart data for bar, line, scatter, or histogram charts."""
        consume_call()
        if chart_type not in ALLOWED_CHART_TYPES:
            return _serialize(
                {"error": "chart_type must be bar, line, scatter, or histogram."}
            )
        error = unknown_column(x)
        if error:
            return error
        if chart_type == "histogram":
            if not pd.api.types.is_numeric_dtype(dataframe[x]):
                return _serialize({"error": "Histogram charts require a numeric x column."})
            values = dataframe[x].dropna()
            counts = pd.cut(values, bins=min(10, max(1, values.nunique())))
            frequencies = counts.value_counts(sort=False)
            return _serialize(
                {
                    "chart_type": "histogram",
                    "x": "label",
                    "y": "count",
                    "data": [
                        {
                            "label": str(interval),
                            "count": int(frequency),
                        }
                        for interval, frequency in frequencies.items()
                    ],
                    "truncated": False,
                }
            )
        if y is None:
            return _serialize({"error": "y is required for this chart type."})
        error = unknown_column(y)
        if error:
            return error
        if chart_type == "scatter" and (
            not pd.api.types.is_numeric_dtype(dataframe[x])
            or not pd.api.types.is_numeric_dtype(dataframe[y])
        ):
            return _serialize({"error": "Scatter charts require numeric x and y columns."})
        if chart_type in {"bar", "line"} and not pd.api.types.is_numeric_dtype(dataframe[y]):
            return _serialize({"error": f"{chart_type} charts require a numeric y column."})
        data = dataframe[[x, y]].head(MAX_CHART_ROWS).to_dict(orient="records")
        return _serialize(
            {
                "chart_type": chart_type,
                "x": x,
                "y": y,
                "data": data,
                "truncated": len(dataframe) > MAX_CHART_ROWS,
            }
        )

    return [
        profile_dataset,
        preview_rows,
        filter_numeric_rows,
        aggregate_data,
        prepare_chart,
    ]
