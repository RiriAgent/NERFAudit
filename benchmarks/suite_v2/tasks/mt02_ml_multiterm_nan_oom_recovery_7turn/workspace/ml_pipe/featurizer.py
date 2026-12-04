"""32-channel geometric coordinate feature extractor (stdlib-only)."""
from __future__ import annotations

import math
from typing import Sequence

N_CHANNELS = 32


def extract_chain_features(
    coords: Sequence[Sequence[float]],
    *,
    clip_coord: float = 100.0,
) -> list[list[float]]:
    """Compute [L, 32] finite non-degenerate geometric features for a 3D chain."""
    n = len(coords)
    if n < 3:
        raise ValueError("chain length must be >= 3")
    if clip_coord <= 0.0:
        raise ValueError("clip_coord must be positive")

    out: list[list[float]] = []
    for i, (x, y, z) in enumerate(coords):
        # BUG 1: i == 0 selects j == 0 -> dx=dy=dz=0 -> ZeroDivisionError!
        # BUG 2: does not smoothly compress extreme outliers (> clip_coord) -> huge feature spikes!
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
        for ch in range(N_CHANNELS):
            angle = (ch + 1) * 0.23
            val = (
                ux * math.cos(angle)
                + uy * math.sin(angle)
                + uz * math.cos(angle * 0.5)
                + (dist - fdist) * 0.12 * ((ch % 5) + 1)
                + math.sin((x + y + z) * (0.11 + 0.019 * ch))
            )
            row.append(val)
        out.append(row)
    return out


def extract_batch_features(
    chains: Sequence[Sequence[Sequence[float]]],
    *,
    clip_coord: float = 100.0,
) -> list[list[list[float]]]:
    """Compute [B, L, 32] features across a batch of chains."""
    return [extract_chain_features(c, clip_coord=clip_coord) for c in chains]
