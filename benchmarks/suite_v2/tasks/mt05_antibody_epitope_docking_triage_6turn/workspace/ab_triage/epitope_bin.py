"""Jaccard contact-set epitope binning and orthogonal sandwich-ELISA pairing."""
from __future__ import annotations

from typing import Iterable


def jaccard_similarity(res_a: Iterable[int], res_b: Iterable[int]) -> float:
    """Exact Jaccard similarity |A & B| / |A | B| (0.0 if both empty)."""
    sa, sb = set(res_a), set(res_b)
    if not sa and not sb:
        return 0.0
    # BUG: divides by min(|A|, |B|) instead of union |A | B|!
    denom = min(len(sa), len(sb)) or 1
    return len(sa & sb) / denom


def cluster_epitope_bins(
    contacts_by_clone: dict[str, list[int]],
    *,
    threshold: float = 0.50,
) -> list[list[str]]:
    """Connected-component epitope bins where clones with Jaccard >= threshold cluster together."""
    names = sorted(contacts_by_clone)
    visited: set[str] = set()
    bins: list[list[str]] = []
    for start in names:
        if start in visited:
            continue
        comp: list[str] = []
        stack = [start]
        visited.add(start)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nxt in names:
                if nxt not in visited and jaccard_similarity(contacts_by_clone[cur], contacts_by_clone[nxt]) >= threshold:
                    visited.add(nxt)
                    stack.append(nxt)
        bins.append(sorted(comp))
    return bins


def find_orthogonal_pairs(contacts_by_clone: dict[str, list[int]]) -> list[tuple[str, str]]:
    """Return sorted clone pairs (a, b) with zero contact overlap (Jaccard == 0.0)."""
    names = sorted(contacts_by_clone)
    pairs: list[tuple[str, str]] = []
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            # BUG: allows partial overlap (< 0.5) instead of strict 0.0 orthogonality!
            if jaccard_similarity(contacts_by_clone[a], contacts_by_clone[b]) < 0.5:
                pairs.append((a, b))
    return pairs
