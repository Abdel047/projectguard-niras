"""Analytics-view med risikofaktorer fra den seneste risikovurdering pr. projekt (til Power BI).

Revision ID: 0003
Revises: 0002
"""
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

# Én række pr. faktor i projektets seneste vurdering. Bidraget er i procentpoint, som i webappen.
VIEW = """
CREATE VIEW analytics.v_fact_risk_factor AS
WITH latest AS (
    SELECT DISTINCT ON (a.project_id) a.id, a.project_id, a.factors, a.assessed_at
    FROM risk_assessment.risk_assessments a
    JOIN project_financials.financial_snapshots s ON s.id = a.snapshot_id
    ORDER BY a.project_id, s.period_end DESC, a.assessed_at DESC
)
SELECT l.id AS assessment_id, l.project_id, f.ordinality::int AS factor_rank,
       f.value->>'feature' AS feature,
       CASE f.value->>'feature'
           WHEN 'budget_burn' THEN 'Budgetforbrug'
           WHEN 'percent_complete' THEN 'Færdiggørelsesgrad'
           WHEN 'burn_minus_progress' THEN 'Budgetforbrug minus fremdrift'
           WHEN 'cost_performance_index' THEN 'Cost Performance Index (CPI)'
           WHEN 'reported_eac_ratio' THEN 'Rapporteret EAC / budget'
           WHEN 'hours_burn' THEN 'Timeforbrug / planlagte timer'
           WHEN 'hours_minus_progress' THEN 'Timeforbrug minus fremdrift'
           WHEN 'time_elapsed' THEN 'Forløbet tid'
           WHEN 'schedule_gap' THEN 'Fremdrift minus forløbet tid'
           WHEN 'cpi_trend' THEN 'Ændring i CPI'
           WHEN 'eac_trend' THEN 'Ændring i EAC'
           WHEN 'cost_velocity' THEN 'Omkostningstakt (seneste periode)'
           WHEN 'log_budget' THEN 'Projektstørrelse'
           ELSE f.value->>'feature'
       END AS factor_name,
       (f.value->>'contribution')::double precision AS contribution_pp
FROM latest l
CROSS JOIN LATERAL jsonb_array_elements(l.factors) WITH ORDINALITY AS f(value, ordinality);
"""


def upgrade() -> None:
    op.execute(VIEW)
    op.execute("GRANT SELECT ON analytics.v_fact_risk_factor TO powerbi_reader")


def downgrade() -> None:
    op.execute("DROP VIEW IF EXISTS analytics.v_fact_risk_factor")
