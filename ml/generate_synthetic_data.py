"""Reproducerbar generator af SYNTETISKE projektøkonomiske data.

Ingen data stammer fra NIRAS. Fordelinger og sammenhænge er antagelser [A],
valgt for at efterligne typiske mønstre i rådgivningsprojekter:

1. Projektets "sande" omkostningsniveau (multiplikator m) er skjult. Problemer
   opstår først efter et tilfældigt tidspunkt (15–60 % af forløbet) og vokser
   gradvist. Alle projekter har desuden opstartsomkostninger, der forsvinder,
   og fremdriften rapporteres med usikkerhed (±4 %). Tidlige signaler er derfor
   støjfyldte – som i praksis.
2. Projektlederens ETC er optimistisk: kun en del af overskridelsen erkendes
   (optimisme-bias), og erkendelsen sker med forsinkelse. Derfor halter den
   traditionelle EAC-regel efter de faktiske tal.
3. 15 % af projekterne får et sent, uforudsigeligt chok (fx scope-ændring),
   så målvariablen ikke er en triviel funktion af de tidlige features.
4. Målvariabel: endelig omkostning > Working Budget × 1,05.

Kør:  python ml/generate_synthetic_data.py   (fast seed = 42)
"""

from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
OVERRUN_TOLERANCE = 0.05
TYPES = ["BUILDINGS", "INFRASTRUCTURE", "ENVIRONMENT", "ENERGY", "DEVELOPMENT_CONSULTING"]
TYPE_WEIGHTS = [0.30, 0.25, 0.15, 0.15, 0.15]
# [A] typeafhængig tilbøjelighed til overskridelse (andel "problemprojekter")
TYPE_PROBLEM_SHARE = {"BUILDINGS": 0.42, "INFRASTRUCTURE": 0.38, "ENVIRONMENT": 0.25,
                      "ENERGY": 0.33, "DEVELOPMENT_CONSULTING": 0.28}
ROOT = Path(__file__).resolve().parents[1]


def month_end(d: date) -> date:
    nxt = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return nxt - timedelta(days=1)


def add_months(d: date, n: int) -> date:
    """Månedens sidste dag n måneder efter d (giver præcis ét snapshot pr. måned)."""
    y, m = divmod(d.month - 1 + n, 12)
    return month_end(date(d.year + y, m + 1, 1))


def s_curve(t: np.ndarray) -> np.ndarray:
    """Fremdrift som funktion af tid (0–1): langsom start, hurtig midte, langsom slutning."""
    return 3 * t**2 - 2 * t**3


def simulate_project(rng: np.random.Generator, idx: int, start: date, active_cutoff: date | None):
    ptype = rng.choice(TYPES, p=TYPE_WEIGHTS)
    budget = float(np.round(np.exp(rng.normal(np.log(4_000_000), 0.9)), -3))
    budget = float(np.clip(budget, 300_000, 60_000_000))
    months = int(np.clip(rng.normal(14, 5), 5, 36))
    hourly_rate = rng.uniform(850, 1150)
    planned_hours = round(budget * 0.85 / hourly_rate)  # 85 % af budgettet er timer [A]

    problem = rng.random() < TYPE_PROBLEM_SHARE[ptype]
    m = rng.normal(1.13, 0.09) if problem else rng.normal(0.97, 0.045)
    shock = rng.random() < 0.15
    shock_size = rng.uniform(0.04, 0.15) if shock else 0.0
    shock_at = rng.uniform(0.65, 0.9)
    slip = rng.uniform(1.0, 1.35) if problem else rng.uniform(0.9, 1.1)  # forsinkelse
    optimism = rng.uniform(0.15, 0.6)  # andel af overskridelsen, PM erkender
    lag = int(rng.integers(1, 4))  # måneders forsinkelse i erkendelsen
    onset = rng.uniform(0.15, 0.6)  # hvornår problemerne begynder at vise sig
    startup_bump = rng.uniform(0.0, 0.25)

    planned_end = add_months(start, months)
    actual_months = max(months, int(round(months * slip)))
    rows, ac, hours = [], 0.0, 0.0
    recognised = []
    for k in range(1, actual_months + 1):
        t = k / actual_months
        prev_pc = rows[-1]["percent_complete"] / 100 if rows else 0.0
        if k < actual_months:
            progress = min(0.99, max(float(s_curve(np.array(t))) + rng.normal(0, 0.01), prev_pc))
        else:
            progress = 1.0
        # Problemer opstår først efter et tilfældigt tidspunkt (onset) og vokser gradvist.
        emergence = float(np.clip((t - onset) / max(0.05, 1 - onset), 0, 1))
        # Opstartsomkostninger (mobilisering) rammer ALLE projekter og forsvinder igen.
        startup = startup_bump * np.exp(-t / 0.12)
        drift = 1 + (m - 1) * emergence + startup + rng.normal(0, 0.035)
        if k < actual_months:  # fremdrift rapporteres med usikkerhed
            progress = float(np.clip(progress * rng.normal(1, 0.04), prev_pc, 0.99))
        extra = shock_size if (shock and t >= shock_at) else 0.0
        target_ac = budget * progress * drift + budget * extra * min(1, (t - shock_at) / 0.1 if shock else 0)
        ac = max(ac, target_ac)
        hours = max(hours, ac * 0.85 / hourly_rate * rng.uniform(0.95, 1.05))
        cpi_now = (budget * progress) / ac if ac else 1.0
        recognised.append(1 / cpi_now if cpi_now > 0 else 1.0)
        seen = recognised[max(0, len(recognised) - 1 - lag)]  # forsinket erkendelse
        perceived = 1 + (seen - 1) * optimism
        etc = max(0.0, budget * (1 - progress) * perceived) if progress < 1 else 0.0
        period = add_months(start, k)
        if active_cutoff and period > active_cutoff:
            break
        rows.append(dict(
            project_ref=f"SYN-{idx:04d}", period_end=period, actual_cost=round(ac, 2),
            estimate_to_complete=round(etc, 2), percent_complete=round(progress * 100, 2),
            actual_hours=round(hours, 1),
        ))
    final_cost = rows[-1]["actual_cost"] if rows and rows[-1]["percent_complete"] >= 100 else None
    project = dict(
        project_ref=f"SYN-{idx:04d}", project_type=ptype, working_budget=budget,
        planned_hours=planned_hours, contract_value=round(budget * rng.uniform(1.08, 1.25), -3),
        start_date=start, planned_end_date=planned_end,
        status="COMPLETED" if final_cost is not None else "ACTIVE", final_cost=final_cost,
        overrun=(final_cost > budget * (1 + OVERRUN_TOLERANCE)) if final_cost is not None else None,
    )
    return project, rows


def generate(n_historical: int, n_active: int, seed: int = SEED):
    rng = np.random.default_rng(seed)
    projects, snaps = [], []
    for i in range(n_historical):
        start = date(2019, 1, 1) + timedelta(days=int(rng.integers(0, 365 * 4)))
        p, rows = simulate_project(rng, i + 1, start, None)
        projects.append(p)
        snaps.extend(rows)
    cutoff = date(2026, 11, 30)
    i = n_historical
    while sum(p["status"] == "ACTIVE" for p in projects) < n_active:
        i += 1
        start = cutoff - timedelta(days=int(rng.integers(60, 600)))
        p, rows = simulate_project(rng, i, start, cutoff)
        if p["status"] == "ACTIVE" and len(rows) >= 2:
            projects.append(p)
            snaps.extend(rows)
    return pd.DataFrame(projects), pd.DataFrame(snaps)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--historical", type=int, default=800)
    ap.add_argument("--active", type=int, default=40)
    ap.add_argument("--out", type=Path, default=ROOT / "data" / "synthetic")
    args = ap.parse_args()
    projects, snaps = generate(args.historical, args.active)
    args.out.mkdir(parents=True, exist_ok=True)
    projects.to_csv(args.out / "projects.csv", index=False)
    snaps.to_csv(args.out / "snapshots.csv", index=False)
    done = projects[projects.status == "COMPLETED"]
    print(f"Projekter: {len(projects)} (afsluttede {len(done)}, aktive {len(projects) - len(done)})")
    print(f"Snapshots: {len(snaps)}")
    print(f"Andel med overskridelse > 5 %: {done.overrun.mean():.1%}")


if __name__ == "__main__":
    main()
