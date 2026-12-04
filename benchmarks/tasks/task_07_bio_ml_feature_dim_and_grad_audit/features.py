"""57-channel structural residue feature extractor (stdlib-only, contains boundary NaN bug)."""
from __future__ import annotations

import math
from typing import Sequence

N_FEAT = 57


def compute_57_features(coords: Sequence[tuple[float, float, float]]) -> list[list[float]]:
    """Return [L, 57] finite non-degenerate geometric/physicochemical features for a residue chain."""
    n = len(coords)
    if n < 3:
        raise ValueError("chain length must be >= 3")
    out: list[list[float]] = []
    for i, (x, y, z) in enumerate(coords):
        # BUG: when i == 0, j = max(0, i - 1) == 0 -> dx=dy=dz=0 -> ZeroDivisionError!
        j = max(0, i - 1)
        nx, ny, nz = coords[j]
        dx, dy, dz = x - nx, y - ny, z - nz
        dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        ux, uy, uz = dx / dist, dy / dist, dz / dist

        k = min(n - 1, i + 1)
        fx, fy, fz = coords[k]
        fdx, fdy, fdz = fx - x, fy - y, fz - z
        fdist = math.sqrt(fdx * fdx + fdy * fdy + fdz * fdz) + 1e-6

        row: list[float] = []
        for ch in range(N_FEAT):
            angle = (ch + 1) * 0.21
            val = (
                ux * math.cos(angle)
                + uy * math.sin(angle)
                + uz * math.cos(angle * 0.5)
                + (dist - fdist) * 0.15 * ((ch % 7) + 1)
                + math.sin((x + y + z) * (0.1 + 0.02 * ch))
            )
            row.append(val)
        out.append(row)
    return out
