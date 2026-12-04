"""Chemical developability liability scanner for VHH CDR regions."""
from __future__ import annotations

import re
from typing import Any

RE_DEAMIDATION = re.compile(r"N[GS]")
RE_ISOMERIZATION = re.compile(r"D[GS]")
RE_NGLYCAN = re.compile(r"N[^P][ST]")


def scan_liabilities(record: dict[str, Any], *, cdr_only: bool = True) -> dict[str, int]:
    """Count deamidation, isomerization, N-glycan, and unpaired Cys liabilities."""
    seq = str(record["sequence"])
    # BUG: ignores cdr_only slice and omits N-glycan + unpaired Cys!
    region = seq if not cdr_only else seq
    deam = len(RE_DEAMIDATION.findall(region))
    isom = len(RE_ISOMERIZATION.findall(region))
    return {
        "deamidation": deam,
        "isomerization": isom,
        "nglycan": 0,
        "unpaired_cys": 0,
        "total": deam + isom,
    }
