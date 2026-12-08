"""Historikbeskyttelse (append-only triggere), standardgrænser og analytics-views til Power BI.

Revision ID: 0002
Revises: 0001
"""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

APPEND_ONLY = [
    ("project_financials", "financial_snapshots"),  # historiske snapshots må ikke overskrives
    ("risk_assessment", "risk_assessments"),  # historiske vurderinger må ikke overskrives
    ("risk_actions", "alert_status_history"),
    ("identity", "audit_log"),
]

VIEWS = """
CREATE SCHEMA IF NOT EXISTS analytics;

-- Dimension: projekter (én række pr. projekt)
CREATE VIEW analytics.v_dim_project AS
SELECT p.id AS project_id, p.project_number, p.name, p.project_type, p.project_manager,
       p.start_date, p.planned_end_date, p.status, p.currency,
       p.working_budget, p.planned_hours, p.contract_value,
       (p.planned_end_date - p.start_date) AS planned_duration_days
FROM project_financials.projects p;

-- Fakta: ét snapshot pr. projekt pr. periode. Budget er IKKE med som måltal her,
-- så det ikke dobbelttælles på tværs af snapshots (budget hentes fra dimensionen).
CREATE VIEW analytics.v_fact_financial_snapshot AS
SELECT s.id AS snapshot_id, s.project_id, s.period_end,
       to_char(s.period_end, 'YYYYMMDD')::int AS date_key,
       s.actual_cost, s.estimate_to_complete,
       s.actual_cost + s.estimate_to_complete AS estimate_at_completion,
       p.working_budget - (s.actual_cost + s.estimate_to_complete) AS budget_variance,
       s.percent_complete, s.actual_hours,
       CASE WHEN s.actual_cost > 0 THEN p.working_budget * s.percent_complete / 100 / s.actual_cost END
           AS cost_performance_index,
       p.working_budget * s.percent_complete / 100 AS earned_value,
       row_number() OVER (PARTITION BY s.project_id ORDER BY s.period_end DESC) = 1 AS is_latest
FROM project_financials.financial_snapshots s
JOIN project_financials.projects p ON p.id = s.project_id;

-- Fakta: risikovurderinger med perioden for det snapshot, de bygger på
CREATE VIEW analytics.v_fact_risk_assessment AS
SELECT a.id AS assessment_id, a.project_id, a.snapshot_id, s.period_end,
       to_char(s.period_end, 'YYYYMMDD')::int AS date_key,
       a.risk_type, a.probability, a.risk_level, a.model_version, a.baseline_flag,
       (a.risk_level = 'HIGH') AS ml_flag, a.assessed_at
FROM risk_assessment.risk_assessments a
JOIN project_financials.financial_snapshots s ON s.id = a.snapshot_id;

-- Fakta: risikoalarmer og deres gennemløbstid
CREATE VIEW analytics.v_fact_risk_alert AS
SELECT r.id AS alert_id, r.project_id, r.risk_type, r.priority, r.status, r.owner,
       r.created_at, r.closed_at, to_char(r.created_at, 'YYYYMMDD')::int AS date_key,
       EXTRACT(EPOCH FROM (coalesce(r.closed_at, now()) - r.created_at)) / 86400 AS days_open,
       (SELECT count(*) FROM risk_actions.mitigation_actions m WHERE m.alert_id = r.id) AS action_count
FROM risk_actions.risk_alerts r;

-- Read model: aktuel status pr. projekt (seneste snapshot + seneste vurdering)
CREATE VIEW analytics.v_project_current AS
SELECT p.project_id, p.project_number, p.name, p.project_type, p.project_manager, p.status,
       p.working_budget, f.period_end, f.actual_cost, f.estimate_at_completion, f.budget_variance,
       f.percent_complete, f.cost_performance_index, ra.probability, ra.risk_level, ra.baseline_flag
FROM analytics.v_dim_project p
LEFT JOIN analytics.v_fact_financial_snapshot f ON f.project_id = p.project_id AND f.is_latest
LEFT JOIN LATERAL (
    SELECT a.probability, a.risk_level, a.baseline_flag FROM analytics.v_fact_risk_assessment a
    WHERE a.project_id = p.project_id ORDER BY a.period_end DESC, a.assessed_at DESC LIMIT 1
) ra ON true;

-- Risikoudvikling pr. periode (bruges i overblikket)
CREATE VIEW analytics.v_assessment_by_period AS
SELECT period_end AS period, probability, risk_level FROM analytics.v_fact_risk_assessment;
"""


def upgrade() -> None:
    op.execute("""
        CREATE OR REPLACE FUNCTION integration.reject_modification() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'Tabellen %.% er append-only: historik må ikke ændres eller slettes',
                TG_TABLE_SCHEMA, TG_TABLE_NAME;
        END; $$ LANGUAGE plpgsql;
    """)
    for schema, table in APPEND_ONLY:
        op.execute(f"""
            CREATE TRIGGER trg_{table}_append_only BEFORE UPDATE OR DELETE ON {schema}.{table}
            FOR EACH ROW EXECUTE FUNCTION integration.reject_modification();
        """)
    op.execute("INSERT INTO risk_assessment.risk_settings (id, medium_threshold, high_threshold, updated_by) "
               "VALUES (1, 0.40, 0.70, 'migration')")
    op.execute(VIEWS)
    # Read-only rolle til Power BI (least privilege). Adgangskode sættes uden for git.
    op.execute("""
        DO $$ BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'powerbi_reader') THEN
                CREATE ROLE powerbi_reader NOLOGIN;
            END IF;
        END $$;
        GRANT USAGE ON SCHEMA analytics TO powerbi_reader;
        GRANT SELECT ON ALL TABLES IN SCHEMA analytics TO powerbi_reader;
    """)


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS analytics CASCADE")
    for schema, table in APPEND_ONLY:
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_append_only ON {schema}.{table}")
    op.execute("DROP FUNCTION IF EXISTS integration.reject_modification()")
    op.execute("DELETE FROM risk_assessment.risk_settings")
