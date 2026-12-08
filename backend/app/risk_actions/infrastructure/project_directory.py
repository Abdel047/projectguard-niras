"""Anti-Corruption Layer: Risk Action Managements eget, snævre syn på projekter.

RAM har kun brug for at vide, hvem der er ansvarlig for et projekt (alarmens
ejer). Oversættelsen fra Project Financial Managements datamodel sker her, så
RAM hverken afhænger af Project-aggregatet eller af Risk Assessments ACL.
Jf. context map: PFM -> RAM (ACL: projektleder som alarmansvarlig).
"""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.project_financials.infrastructure.orm import ProjectRow

UNKNOWN_OWNER = "ukendt"


class ProjectDirectory:
    def __init__(self, session: Session) -> None:
        self.s = session

    def responsible_manager(self, project_id: uuid.UUID) -> str:
        row = self.s.get(ProjectRow, project_id)
        return row.project_manager if row else UNKNOWN_OWNER
