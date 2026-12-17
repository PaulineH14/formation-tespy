"""Caractéristiques et régulations du Rankine hors nominal."""

from dataclasses import dataclass, replace
from math import isclose, isfinite
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from tespy.tools.characteristics import CharLine
from tespy.tools.helpers import TESPyNetworkError

from .rankine import RankineInputs, RankineModel, build_rankine, performance
from .validation import Check, minimum_condenser_approach, validate_rankine

RELATIVE_FLOW = (0.4, 0.6, 0.8, 1.0, 1.5)
FACTORS = {
    "pump_eta": (0.82, 0.91, 0.98, 1.00, 0.92),
    "turbine_eta": (0.94, 0.965, 0.99, 1.00, 0.96),
    "condenser_water": (0.85, 0.90, 0.95, 1.00, 1.06),
    "condenser_air": (0.53, 0.68, 0.85, 1.00, 1.35),
}
AIR_FLOW_MIN = 150.0
AIR_FLOW_MAX = 460.0
PRESSURE_TOL_PA = 1.0
Strategy = Literal["air_constant", "pression_regulee"]


@dataclass(frozen=True)
class Scenario:
    name: str
    heat_load: float
    ambient_c: float = 20.0
    air_flow_kg_s: float = 320.0


@dataclass(frozen=True)
class OffdesignReference:
    inputs: RankineInputs
    model: RankineModel
    state: dict | Path


@dataclass
class OffdesignResult:
    scenario: Scenario
    strategy: Strategy
    control: str
    model: RankineModel | None = None
    target_pa: float | None = None
    diagnostic: str = ""


def configure_offdesign(model: RankineModel) -> None:
    def line(name: str) -> CharLine:
        return CharLine(x=np.array(RELATIVE_FLOW), y=np.array(FACTORS[name]), extrapolate=False)

    model.pump.set_attr(
        design=["eta_s"], offdesign=["eta_s_char"], eta_s_char=line("pump_eta"),
    )
    model.turbine.set_attr(
        design=["eta_s"], offdesign=["eta_s_char", "cone"], eta_s_char=line("turbine_eta"),
    )
    model.condenser.set_attr(
        offdesign=["UA_char", "zeta1_d4", "zeta2_d4"],
        UA_char1=line("condenser_water"), UA_char2=line("condenser_air"),
    )


def create_reference(
    path: Path | None = None, inputs: RankineInputs = RankineInputs()
) -> OffdesignReference:
    model = build_rankine(inputs)
    configure_offdesign(model)
    model.network.solve("design")
    report = validate_rankine(model)
    if not all(check.passed for check in report):
        raise RuntimeError(f"Référence Design inadmissible : {[c for c in report if not c.passed]}")
    if path is None:
        return OffdesignReference(inputs, model, model.network.save())
    path.parent.mkdir(parents=True, exist_ok=True)
    model.network.save(path)
    return OffdesignReference(inputs, model, path)


def simulate(
    reference: OffdesignReference, scenario: Scenario, strategy: Strategy = "air_constant"
) -> OffdesignResult:
    if strategy not in ("air_constant", "pression_regulee"):
        raise ValueError(f"Stratégie inconnue : {strategy}")
    if not isfinite(scenario.heat_load) or scenario.heat_load <= 0:
        raise ValueError("La charge thermique relative doit être positive.")

    def solve_at_flow(flow: float) -> RankineModel:
        inputs = replace(
            reference.inputs,
            boiler_heat_w=scenario.heat_load * reference.inputs.boiler_heat_w,
            air_temperature_c=scenario.ambient_c,
            air_flow_kg_s=flow,
        )
        model = build_rankine(inputs)
        configure_offdesign(model)
        model.network.solve("offdesign", design_path=reference.state, init_path=reference.state)
        return model

    target = None
    try:
        if strategy == "air_constant":
            if not AIR_FLOW_MIN <= scenario.air_flow_kg_s <= AIR_FLOW_MAX:
                raise ValueError("Débit d’air imposé hors des capacités fictives.")
            model = solve_at_flow(scenario.air_flow_kg_s)
            return OffdesignResult(scenario, strategy, "débit imposé", model)

        target = reference.model.connections["W3"].p.val_SI
        evaluated = {}

        def pressure_error(flow: float) -> float:
            if flow not in evaluated:
                evaluated[flow] = solve_at_flow(flow)
            point = evaluated[flow]
            pressure = point.connections["W3"].p.val_SI if point.converged else float("nan")
            if not isfinite(pressure):
                status = getattr(point.network, "status", None)
                raise RuntimeError(f"Essai de régulation à {flow:.3f} kg/s, statut TESPy {status}.")
            return pressure - target

        nominal_flow = reference.inputs.air_flow_kg_s
        if AIR_FLOW_MIN <= nominal_flow <= AIR_FLOW_MAX and abs(pressure_error(nominal_flow)) <= PRESSURE_TOL_PA:
            return OffdesignResult(scenario, strategy, "consigne atteinte", evaluated[nominal_flow], target)

        low_error = pressure_error(AIR_FLOW_MIN)
        high_error = pressure_error(AIR_FLOW_MAX)
        if low_error <= high_error:
            raise RuntimeError("La pression n’a pas baissé entre les deux bornes de débit.")
        if abs(low_error) <= PRESSURE_TOL_PA:
            return OffdesignResult(scenario, strategy, "consigne atteinte", evaluated[AIR_FLOW_MIN], target)
        if abs(high_error) <= PRESSURE_TOL_PA:
            return OffdesignResult(scenario, strategy, "consigne atteinte", evaluated[AIR_FLOW_MAX], target)
        if low_error < 0:
            return OffdesignResult(scenario, strategy, "butée basse", evaluated[AIR_FLOW_MIN], target)
        if high_error > 0:
            return OffdesignResult(scenario, strategy, "butée haute", evaluated[AIR_FLOW_MAX], target)

        flow = brentq(pressure_error, AIR_FLOW_MIN, AIR_FLOW_MAX, xtol=1e-3, maxiter=30)
        error = pressure_error(flow)
        status = "consigne atteinte" if abs(error) <= PRESSURE_TOL_PA else "écart de consigne"
        return OffdesignResult(scenario, strategy, status, evaluated[flow], target)
    except (TESPyNetworkError, ValueError, ArithmeticError, RuntimeError) as error:
        return OffdesignResult(scenario, strategy, "échec", target_pa=target,
                               diagnostic=str(error).split("\n", 1)[0])


def _flow_ratios(reference: RankineModel, model: RankineModel) -> dict[str, float]:
    actual = model.connections
    nominal = reference.connections
    return {
        "pump_eta": actual["W0"].v.val_SI / nominal["W0"].v.val_SI,
        "turbine_eta": actual["W2"].m.val_SI / nominal["W2"].m.val_SI,
        "condenser_water": actual["W3"].m.val_SI / nominal["W3"].m.val_SI,
        "condenser_air": actual["A1"].m.val_SI / nominal["A1"].m.val_SI,
    }


def validate_offdesign(reference: OffdesignReference, result: OffdesignResult) -> list[Check]:
    point = result.model
    if point is None:
        return [Check("Simulation Offdesign", result.diagnostic, "point calculé", False)]
    checks = validate_rankine(point)
    if not point.converged:
        return checks

    ratios = _flow_ratios(reference.model, point)
    for name, ratio in ratios.items():
        low, high = RELATIVE_FLOW[0], RELATIVE_FLOW[-1]
        checks.append(Check(f"Domaine caractéristique · {name}", ratio, f"[{low}, {high}]",
                            low <= ratio <= high))
    factors = {name: np.interp(ratio, RELATIVE_FLOW, FACTORS[name])
               for name, ratio in ratios.items()}
    expected_ua_factor = 2 / (1 / factors["condenser_water"] + 1 / factors["condenser_air"])
    for name, actual, expected in (
        ("Rendement pompe", point.pump.eta_s.val_SI,
         reference.model.pump.eta_s.val_SI * factors["pump_eta"]),
        ("Rendement turbine", point.turbine.eta_s.val_SI,
         reference.model.turbine.eta_s.val_SI * factors["turbine_eta"]),
        ("UA condenseur", point.condenser.UA.val_SI,
         reference.model.condenser.UA.val_SI * expected_ua_factor),
        ("Coefficient de perte eau", point.condenser.zeta1_d4.val_SI,
         reference.model.condenser.zeta1_d4.val_SI),
        ("Coefficient de perte air", point.condenser.zeta2_d4.val_SI,
         reference.model.condenser.zeta2_d4.val_SI),
    ):
        checks.append(Check(name, abs(actual - expected),
                            "écart absolu ≤ 1e-9 ou relatif ≤ 1e-6",
                            isclose(actual, expected, rel_tol=1e-6, abs_tol=1e-9)))
    return checks


def study_results(reference: OffdesignReference, results: list[OffdesignResult]) -> pd.DataFrame:
    rows = []
    for result in results:
        point = result.model
        checks = validate_offdesign(reference, result)
        failures = [check.name for check in checks if not check.passed]
        row = {
            "scenario": result.scenario.name, "strategie": result.strategy,
            "charge": result.scenario.heat_load, "T air [°C]": result.scenario.ambient_c,
            "regulation": result.control, "statut TESPy": getattr(getattr(point, "network", None), "status", None),
            "convergence": point is not None and point.converged,
            "admissible": not failures, "diagnostic": result.diagnostic or " | ".join(failures),
        }
        if point is not None and point.converged:
            c = point.connections
            values = performance(point)
            error = None if result.target_pa is None else c["W3"].p.val_SI - result.target_pa
            row.update({
                "Q chaudière [MW]": values.heat_input_w / 1e6,
                "P turbine [MW]": values.turbine_output_w / 1e6,
                "P mécanique nette [MW]": values.mechanical_net_w / 1e6,
                "Rendement [%]": 100 * values.thermal_efficiency,
                "η pompe [%]": 100 * point.pump.eta_s.val_SI,
                "η turbine [%]": 100 * point.turbine.eta_s.val_SI,
                "p W2 [bar abs.]": c["W2"].p.val, "p W3 [bar abs.]": c["W3"].p.val,
                "T W3 [°C]": c["W3"].T.val, "T A2 [°C]": c["A2"].T.val,
                "Débit eau [kg/s]": c["W2"].m.val_SI, "Débit air [kg/s]": c["A1"].m.val_SI,
                "Approche haute [K]": point.condenser.ttd_u.val_SI,
                "Approche basse [K]": point.condenser.ttd_l.val_SI,
                "Approche min [K]": minimum_condenser_approach(point),
                "UA [kW/K]": values.condenser_ua_w_k / 1000,
                "Δp eau [Pa]": point.condenser.dp1.val_SI,
                "Δp air [Pa]": point.condenser.dp2.val_SI,
                "Titre W3 [-]": c["W3"].x.val_SI if c["W3"].phase.val == "tp" else None,
                "Écart consigne [Pa]": error,
                "Résidu énergie [W]": abs(values.heat_input_w - values.heat_rejected_w
                                         - values.mechanical_net_w),
            })
        rows.append(row)
    return pd.DataFrame(rows)
