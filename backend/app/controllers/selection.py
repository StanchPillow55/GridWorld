"""Forecast ranking used by simulation-guided controllers.

A terminating simulation is not a thermal loading. Surviving forecasts are
compared with each other. The current observed rho is not a forecast of any
candidate, including do-nothing.
"""

from typing import Optional


def better_forecast(
    candidate_rho: float,
    candidate_done: bool,
    incumbent_rho: Optional[float],
    incumbent_done: bool,
) -> bool:
    if candidate_done or candidate_rho >= 900.0:
        return False
    if incumbent_rho is None or incumbent_done:
        return True
    return candidate_rho < incumbent_rho
