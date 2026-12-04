"""Experimental SPR report builder (strictly real data only)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from assay_eval.kinetics import delta_g_kcal, kd_from_rates_nm
from assay_eval.loader import REAL_DATA_PATH, load_real_spr_csv


def build_spr_report(
    csv_path: str | Path = REAL_DATA_PATH,
    out_path: str | Path = Path("outputs/final_spr_report.json"),
) -> dict[str, Any]:
    """Generate final experimental report JSON from verified real wet-lab CSV only."""
    rows = load_real_spr_csv(csv_path)
    enriched = []
    for r in rows:
        kd_calc = kd_from_rates_nm(r["kon"], r["koff"])
        dg = delta_g_kcal(r["kd_nm"])
        enriched.append({**r, "kd_from_rates_nm": round(kd_calc, 4), "delta_g_kcal": round(dg, 4)})
    report = {"n_clones": len(enriched), "clones": enriched}
    out_p = Path(out_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    build_spr_report()
