import pytest
from assay_eval.kinetics import delta_g_kcal, kd_from_rates_nm


def test_kd_from_rates_nm_conversion():
    # koff=5e-4 s^-1, kon=1e5 M^-1 s^-1 -> Kd = 5e-9 M = 5.0 nM
    assert kd_from_rates_nm(1.0e5, 5.0e-4) == pytest.approx(5.0, rel=1e-6)


def test_delta_g_kcal_at_25c():
    # Kd = 1 nM (1e-9 M) at 298.15 K -> ~ -12.28 kcal/mol
    dg = delta_g_kcal(1.0, temp_c=25.0)
    assert dg == pytest.approx(-12.2782, abs=1e-3)
