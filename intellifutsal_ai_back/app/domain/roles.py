"""Which role keys the position-specific prescriptions of the knowledge layer.

The physique-based role estimate is a divergence indicator, never a positional
decision. When the client sends the role assigned by the coaching staff, the
position-specific prescriptions follow that role and the estimate is reported
next to it; only when no role is sent does the estimate stand in for it.
"""
from typing import Any, Dict, Optional, Tuple

from .constants import POSITIONS_CATEGORIES, PlayerPosition

ROLE_BY_NAME: Dict[str, int] = {p.name: p.value for p in PlayerPosition}


class InvalidRoleError(ValueError):
    """The supplied coach-assigned role is not one of the four futsal roles."""


def resolve_prescription_role(raw: Optional[Any], estimate: int) -> Tuple[int, str]:
    """Return (role id, source) where source is 'coach' or 'estimate'."""
    if raw is None or str(raw).strip() == "":
        return int(estimate), "estimate"
    key = str(raw).strip().upper()
    if key not in ROLE_BY_NAME:
        raise InvalidRoleError(
            f"Rol no reconocido: '{raw}'. Valores admitidos: {', '.join(ROLE_BY_NAME)}")
    return ROLE_BY_NAME[key], "coach"


def role_report(role_id: int, source: str, estimate: int) -> Dict[str, Any]:
    """Fields added to every single-athlete response that serves prescriptions."""
    return {
        "prescriptionRole": {
            "source": source,
            "clusterId": int(role_id),
            "clusterName": POSITIONS_CATEGORIES.get(role_id, f"Perfil desconocido ({role_id})"),
        },
        "roleDivergence": bool(source == "coach" and int(role_id) != int(estimate)),
    }
