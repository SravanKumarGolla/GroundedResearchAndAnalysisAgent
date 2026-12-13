"""Structured response models used by the CSV analysis agent."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CSVAnalysisResponse(BaseModel):
    """Structured final answer returned to the Streamlit chat."""

    status: Literal["answered", "insufficient_data", "unsupported"] = Field(
        description="Whether the CSV supports the answer or the request is unsupported."
    )
    answer: str = Field(
        description="A concise response grounded only in the dataset tool results."
    )
