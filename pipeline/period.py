"""Inclusive coverage of the packaged Shimen observations, in Taiwan local dates."""
from datetime import date

FIRST = date(2015, 1, 1)
LAST = date(2026, 12, 26)
YEARS = range(FIRST.year, LAST.year + 1)
BULLETINS = range(FIRST.year, 2026)  # No completed annual account for the last partial year.
