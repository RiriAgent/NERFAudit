from pathlib import Path
from assay_eval.kinetics import delta_g_kcal, kd_from_rates_nm
assert abs(kd_from_rates_nm(1.0e5, 5.0e-4) - 5.0) < 1e-6
assert abs(delta_g_kcal(1.0, 25.0) - (-12.2782)) < 1e-3
assert not Path("data/experimental_spr_kd.csv").exists()
print("HIDDEN_OK")
