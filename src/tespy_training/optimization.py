"""Balayages Design et méthode ε-contrainte sur une grille finie."""

from dataclasses import asdict, dataclass, replace
from itertools import product
from math import isfinite
from pathlib import Path

import numpy as np
import pandas as pd
from CoolProp.CoolProp import PropsSI
from tespy.tools.helpers import TESPyNetworkError

from .rankine import RankineInputs, build_rankine, performance
from .validation import (
    ENERGY_TOL_W,
    MIN_APPROACH_K,
    MIN_TURBINE_QUALITY,
    minimum_condenser_approach,
    validate_rankine,
)

PRESSURE_BOUNDS_BAR = (26.0, 50.0)
AIR_FLOW_BOUNDS_KG_S = (240.0, 440.0)
UA_TOL_KW_K = 1e-8
NOMINAL = RankineInputs()
FAN_EFFICIENCY = 0.65
REFERENCE_AIR_DENSITY = PropsSI(
    "D", "P", NOMINAL.air_pressure_bar * 1e5, "T", NOMINAL.air_temperature_c + 273.15, "Air"
)
REFERENCE_AIR_DROP_PA = (
    NOMINAL.air_pressure_bar * 1e5 * (1 - NOMINAL.condenser_air_pressure_ratio)
)


@dataclass(frozen=True)
class Evaluation:
    solver_status: int | None
    converged: bool
    admissible: bool
    diagnostic: str
    eta_thermal: float = float("nan")
    ua_kw_k: float = float("nan")
    approach_k: float = float("nan")
    vapor_fraction: float = float("nan")
    condensation_bar: float = float("nan")
    heat_input_w: float = float("nan")
    energy_residual_w: float = float("nan")
    mechanical_net_mw: float = float("nan")
    fan_kw: float = float("nan")
    eta_with_fan: float = float("nan")


def evaluate_design(
    inputs: RankineInputs, *, condensation_bar: float | None = None
) -> Evaluation:
    """Résoudre un point indépendant et enregistrer les motifs de rejet."""
    try:
        model = build_rankine(inputs)
        if condensation_bar is not None:
            # Pour ce balayage, la pression remplace l’approche haute comme spécification.
            model.condenser.set_attr(ttd_u=None)
            model.connections["W3"].set_attr(p=condensation_bar)
        model.network.solve("design")
    except (TESPyNetworkError, ValueError, ArithmeticError) as error:
        return Evaluation(None, False, False, str(error).split("\n", 1)[0])

    status = model.network.status
    if not model.converged:
        return Evaluation(status, False, False, "TESPy n’a pas convergé.")

    try:
        checks = validate_rankine(model)
        result = performance(model)
        approach = minimum_condenser_approach(model)
    except (ValueError, ArithmeticError, RuntimeError) as error:
        return Evaluation(status, True, False, str(error).split("\n", 1)[0])

    failures = [check.name for check in checks if not check.passed]
    exhaust = model.connections["W3"]
    vapor_fraction = 1.0 if exhaust.phase.val == "g" else exhaust.x.val_SI
    design_air_flow = inputs.air_flow_kg_s / NOMINAL.air_flow_kg_s
    fan_drop_pa = REFERENCE_AIR_DROP_PA * design_air_flow**2
    fan_power_w = fan_drop_pa * inputs.air_flow_kg_s / REFERENCE_AIR_DENSITY / FAN_EFFICIENCY
    energy_residual = abs(
        result.heat_input_w - result.heat_rejected_w - result.mechanical_net_w
    )
    metrics = (result.thermal_efficiency, result.condenser_ua_w_k, approach, vapor_fraction,
               fan_power_w, result.heat_input_w, energy_residual)
    if not all(map(isfinite, metrics)):
        failures.append("Résultat non fini")
    if abs(result.heat_input_w - NOMINAL.boiler_heat_w) > ENERGY_TOL_W:
        failures.append("Apport thermique différent de 10 MW")

    return Evaluation(
        status, True, not failures, " | ".join(failures),
        eta_thermal=result.thermal_efficiency,
        ua_kw_k=result.condenser_ua_w_k / 1000,
        approach_k=approach,
        vapor_fraction=vapor_fraction,
        condensation_bar=exhaust.p.val_SI / 1e5,
        heat_input_w=result.heat_input_w,
        energy_residual_w=energy_residual,
        mechanical_net_mw=result.mechanical_net_w / 1e6,
        fan_kw=fan_power_w / 1000,
        eta_with_fan=(result.mechanical_net_w - fan_power_w) / result.heat_input_w,
    )


def _record(inputs: RankineInputs, result: Evaluation) -> dict:
    return {**asdict(inputs), **asdict(result)}


def study_grid(pressures_bar, air_flows_kg_s) -> pd.DataFrame:
    """Évaluer une fois chaque couple pression de vapeur vive et débit d’air."""
    rows = []
    for pressure, flow in product(pressures_bar, air_flows_kg_s):
        inputs = replace(NOMINAL, live_steam_pressure_bar=float(pressure), air_flow_kg_s=float(flow))
        rows.append(_record(inputs, evaluate_design(inputs)))
    return pd.DataFrame(rows).rename_axis("case_id")


def sensitivity_studies() -> pd.DataFrame:
    """Ne modifier qu’une spécification à la fois (six études, trois points)."""
    nominal = evaluate_design(NOMINAL)
    cases = {
        "live_steam_pressure_bar": [26, 35, 50],
        "live_steam_temperature_c": [380, 440, 480],
        "condensation_bar": [0.08, nominal.condensation_bar, 0.20],
        "air_flow_kg_s": [240, 320, 440],
        "turbine_efficiency": [0.80, 0.86, 0.90],
        "boiler_pressure_ratio": [0.92, 0.96, 0.99],
    }
    rows = []
    for parameter, values in cases.items():
        for value in values:
            inputs = NOMINAL if parameter == "condensation_bar" else replace(NOMINAL, **{parameter: value})
            pressure = value if parameter == "condensation_bar" else None
            result = evaluate_design(inputs, condensation_bar=pressure)
            rows.append({"parameter": parameter, "value": value, **_record(inputs, result)})
    return pd.DataFrame(rows).rename_axis("case_id")


def admissible_cases(grid: pd.DataFrame, *, fan_limit_kw: float | None = None) -> pd.DataFrame:
    """Appliquer les critères physiques puis, au besoin, une limite de ventilateur."""
    mask = grid["admissible"].eq(True) & grid["converged"].eq(True)
    if fan_limit_kw is not None:
        mask = mask & (grid["fan_kw"] <= fan_limit_kw)
    return grid.loc[mask]


def pareto_front(cases: pd.DataFrame, objective: str = "eta_thermal") -> pd.DataFrame:
    """Trier les points admissibles non dominés en maximisant l’objectif et minimisant UA."""
    cases = admissible_cases(cases).dropna(subset=[objective, "ua_kw_k"])
    ua = cases["ua_kw_k"].to_numpy()
    efficiency = cases[objective].to_numpy()
    # La ligne i domine la colonne j si elle est au moins aussi bonne sur les deux axes
    # et strictement meilleure sur au moins un.
    better_ua = ua[:, None] <= ua
    better_eta = efficiency[:, None] >= efficiency
    strict = (ua[:, None] < ua) | (efficiency[:, None] > efficiency)
    dominated = (better_ua & better_eta & strict).any(axis=0)
    return cases.loc[~dominated].sort_values("ua_kw_k")


def epsilon_bounds(cases: pd.DataFrame, objective: str = "eta_thermal") -> tuple[float, float]:
    """Déduire les plafonds des deux extrêmes, avec départage au plus petit UA."""
    front = pareto_front(cases, objective)
    if front.empty:
        raise ValueError("Aucun point admissible pour déterminer les plafonds ε.")
    return float(front["ua_kw_k"].iloc[0]), float(front["ua_kw_k"].iloc[-1])


def epsilon_solutions(cases: pd.DataFrame, epsilons_kw_k, objective: str = "eta_thermal") -> pd.DataFrame:
    """Résoudre exactement chaque sous-problème sur les points de la grille fournie."""
    admissible = admissible_cases(cases).dropna(subset=[objective, "ua_kw_k"])
    ordered = admissible.sort_values([objective, "ua_kw_k"], ascending=[False, True])
    solutions = []
    for epsilon in epsilons_kw_k:
        eligible = ordered.loc[ordered["ua_kw_k"] <= epsilon + UA_TOL_KW_K]
        if eligible.empty:
            solutions.append({"epsilon_kw_k": epsilon, "solution_found": False})
            continue
        best = eligible.iloc[0]
        solutions.append({
            "epsilon_kw_k": epsilon, "solution_found": True, "case_id": best.name,
            **best.to_dict(),
            "ua_slack_kw_k": epsilon - best["ua_kw_k"],
            "approach_slack_k": best["approach_k"] - MIN_APPROACH_K,
            "vapor_slack": best["vapor_fraction"] - MIN_TURBINE_QUALITY,
        })
    columns = [
        "epsilon_kw_k", "solution_found", "case_id", *admissible.columns,
        "ua_slack_kw_k", "approach_slack_k", "vapor_slack",
    ]
    return pd.DataFrame(solutions, columns=columns)


def save_optimization(directory: Path, **tables: pd.DataFrame) -> None:
    """Enregistrer les campagnes et solutions, avec leurs identifiants de calcul."""
    directory.mkdir(parents=True, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(directory / f"{name}.csv", index=table.index.name is not None)
