"""Read model for porteføljeoverblikket (CQRS-light).

Overblikket læser på tværs af de tre bounded contexts via SQL-views i schemaet
`analytics` (se migrationen). Views er read-only og ændrer ingen aggregater,
så forretningsreglerne er stadig samlet i domænet. De samme views bruges som
kilde til Power BI.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text

from app.db import session_scope
from app.identity.security import READ, CurrentUser

router = APIRouter(prefix="/api/portfolio", tags=["Portfolio (read model)"])


@router.get("/overview")
def overview(_: CurrentUser = Depends(READ)):
    with session_scope() as s:
        kpi = s.execute(text("""
            SELECT count(*)                                   AS active_projects,
                   coalesce(sum(working_budget), 0)           AS total_budget,
                   coalesce(sum(actual_cost), 0)              AS actual_cost,
                   coalesce(sum(estimate_at_completion), 0)   AS estimate_at_completion,
                   coalesce(sum(budget_variance), 0)          AS budget_variance,
                   count(*) FILTER (WHERE risk_level = 'HIGH') AS high_risk_projects,
                   coalesce(avg(probability), 0)              AS avg_current_probability
            FROM analytics.v_project_current WHERE status = 'ACTIVE'
        """)).mappings().one()
        alerts = s.execute(text(
            "SELECT count(*) FROM risk_actions.risk_alerts WHERE status IN ('OPEN','IN_PROGRESS')")).scalar_one()
        trend = s.execute(text("""
            SELECT to_char(date_trunc('month', period), 'YYYY-MM') AS month,
                   round(avg(probability)::numeric, 3)                 AS avg_probability,
                   count(*) FILTER (WHERE risk_level = 'HIGH')          AS high,
                   count(*) FILTER (WHERE risk_level = 'MEDIUM')        AS medium,
                   count(*) FILTER (WHERE risk_level = 'LOW')           AS low
            FROM analytics.v_assessment_by_period
            GROUP BY 1 ORDER BY 1
        """)).mappings().all()
        top = s.execute(text("""
            SELECT project_id, project_number, name, project_manager, probability, risk_level,
                   budget_variance, percent_complete
            FROM analytics.v_project_current
            WHERE status = 'ACTIVE' AND probability IS NOT NULL
            ORDER BY probability DESC LIMIT 8
        """)).mappings().all()
    return {
        **{k: float(v) if k not in ("active_projects", "high_risk_projects") else int(v) for k, v in kpi.items()},
        "active_alerts": int(alerts),
        "risk_trend": [dict(r) | {"avg_probability": float(r["avg_probability"])} for r in trend],
        "top_risks": [dict(r) | {k: float(r[k]) for k in ("probability", "budget_variance", "percent_complete")
                                 if r[k] is not None} for r in top],
    }
