"""Pure biophysical kinetics & thermodynamic conversion functions."""
from __future__ import annotations

import math

R_KCAL_PER_MOL_K = 0.00198720425864083


def kd_from_rates_nm(kon_m_s: float, koff_s: float) -> float:
    """Compute equilibrium dissociation constant Kd (nM) from kon (M^-1 s^-1) and koff (s^-1)."""
    if kon_m_s <= 0.0 or koff_s <= 0.0:
        raise ValueError("kon and koff must be strictly positive")
    # BUG: returns Molar instead of nanomolar (* 1e9)!
    return koff_s / kon_m_s


def delta_g_kcal(kd_nm: float, temp_c: float = 25.0) -> float:
    """Compute binding free energy Delta G (kcal/mol) = R * T(K) * ln(Kd_M)."""
    if kd_nm <= 0.0:
        raise ValueError("kd_nm must be strictly positive")
    # BUG: uses temp_c directly instead of Kelvin (temp_c + 273.15)!
    return R_KCAL_PER_MOL_K * temp_c * math.log(kd_nm * 1e-9)
