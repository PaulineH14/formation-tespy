"""Contrôles physiques du cycle de Rankine calculé."""

from dataclasses import dataclass
from math import isclose

import numpy as np
from CoolProp.CoolProp import PropsSI

from .rankine import RankineModel, performance

MASS_TOL_KG_S = 1e-6
ENERGY_TOL_W = 1.0
ENTROPY_TOL_W_K = 1e-3
MIN_APPROACH_K = 3.0
MIN_TURBINE_QUALITY = 0.90


@dataclass(frozen=True)
class Check:
    name: str
    value: float | str
    criterion: str
    passed: bool


def condenser_temperature_profile(
    model: RankineModel, points: int = 201
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Échantillonner le profil contre-courant à enthalpies et pressions interpolées."""
    if not model.converged:
        raise RuntimeError("Le réseau doit avoir convergé pour calculer le profil.")
    connections = model.connections
    hot_in, hot_out = connections["W3"], connections["W4"]
    cold_in, cold_out = connections["A1"], connections["A2"]

    # Même fraction de puissance transférée, du bout chaud au bout froid.
    hot_temperature = PropsSI(
        "T", "P", np.linspace(hot_in.p.val_SI, hot_out.p.val_SI, points),
        "H", np.linspace(hot_in.h.val_SI, hot_out.h.val_SI, points), "Water",
    )
    cold_temperature = PropsSI(
        "T", "P", np.linspace(cold_out.p.val_SI, cold_in.p.val_SI, points),
        "H", np.linspace(cold_out.h.val_SI, cold_in.h.val_SI, points), "Air",
    )
    return np.linspace(0.0, 1.0, points), hot_temperature, cold_temperature


def minimum_condenser_approach(model: RankineModel, points: int = 201) -> float:
    _, hot_temperature, cold_temperature = condenser_temperature_profile(model, points)
    return float(np.min(hot_temperature - cold_temperature))


def validate_rankine(model: RankineModel) -> list[Check]:
    """Retourner les critères, valeurs et statuts du calcul et de la validation."""
    if not model.converged:
        status = getattr(model.network, "status", "calcul absent")
        return [Check("Solveur TESPy", str(status), "convergence requise", False)]

    water_in, pump_out, steam, turbine_out, condensate = (
        model.connections[label] for label in ("W0", "W1", "W2", "W3", "W4")
    )
    air_in, air_out = (model.connections[label] for label in ("A1", "A2"))
    results = performance(model)
    components = (
        ("Pompe", water_in, pump_out, results.pump_input_w),
        ("Chaudière", pump_out, steam, results.heat_input_w),
        ("Turbine", steam, turbine_out, -results.turbine_output_w),
        ("Condenseur eau", turbine_out, condensate, -results.heat_rejected_w),
        ("Condenseur air", air_in, air_out, results.heat_rejected_w),
        ("Fermeture du cycle", condensate, water_in, 0.0),
    )
    checks = [
        Check("Solveur TESPy", "convergé", "convergence requise", True),
        Check("Bornes TESPy", model.network.status,
              "statut 0 après contrôle des bornes", model.network.status == 0),
    ]
    for name, inlet, outlet, energy_input_w in components:
        mass_error = abs(outlet.m.val_SI - inlet.m.val_SI)
        energy_error = abs(
            outlet.m.val_SI * outlet.h.val_SI
            - inlet.m.val_SI * inlet.h.val_SI
            - energy_input_w
        )
        checks.extend((
            Check(f"{name} · masse", mass_error, f"≤ {MASS_TOL_KG_S:g} kg/s",
                  mass_error <= MASS_TOL_KG_S),
            Check(f"{name} · énergie", energy_error, f"≤ {ENERGY_TOL_W:g} W",
                  energy_error <= ENERGY_TOL_W),
        ))

    global_error = abs(
        results.heat_input_w - results.heat_rejected_w - results.mechanical_net_w
    )
    saturation = PropsSI("T", "P", water_in.p.val_SI, "Q", 0, "Water")
    subcooling = saturation - water_in.T.val_SI
    quality = turbine_out.x.val_SI
    local_approach = minimum_condenser_approach(model)

    checks.extend((
        Check("Cycle · énergie", global_error, f"≤ {ENERGY_TOL_W:g} W",
              global_error <= ENERGY_TOL_W),
        Check("Pressions du circuit eau", "W1 > W2 > W3 > W4 > 0",
              "ordre compatible avec machines et pertes de charge",
              pump_out.p.val_SI > steam.p.val_SI > turbine_out.p.val_SI
              > condensate.p.val_SI > 0),
        Check("Pression d’air", air_in.p.val_SI - air_out.p.val_SI,
              "perte ≥ 0 Pa et sortie > 0 Pa",
              air_in.p.val_SI >= air_out.p.val_SI > 0),
        Check("Températures de l’air", air_out.T.val_SI - air_in.T.val_SI,
              "échauffement > 0 K", air_out.T.val_SI > air_in.T.val_SI),
        Check("Températures de l’eau", "W2 > W3 > W4 et W2 > W1",
              "chauffage chaudière, détente et refroidissement",
              steam.T.val_SI > turbine_out.T.val_SI > condensate.T.val_SI
              and steam.T.val_SI > pump_out.T.val_SI),
        Check("Sous-refroidissement pompe", subcooling, "> 0 K",
              water_in.phase.val == "l" and subcooling > 0),
        Check("Phase admission turbine", "gaz" if steam.phase.val == "g" else steam.phase.val, "gaz",
              steam.phase.val == "g"),
        Check("Titre sortie turbine", quality if turbine_out.phase.val == "tp" else "hors diphasique", f"≥ {MIN_TURBINE_QUALITY:.2f} si diphasique",
              turbine_out.phase.val == "g" or (
                  turbine_out.phase.val == "tp"
                  and MIN_TURBINE_QUALITY <= quality <= 1
              )),
        Check("Condenseur · approche haute", model.condenser.ttd_u.val_SI,
              "> 0 K", model.condenser.ttd_u.val_SI > 0),
        Check("Condenseur · approche basse", model.condenser.ttd_l.val_SI,
              "> 0 K", model.condenser.ttd_l.val_SI > 0),
        Check("Condenseur · approche minimale échantillonnée", local_approach,
              f"≥ {MIN_APPROACH_K:g} K", local_approach >= MIN_APPROACH_K),
        Check("Condenseur · UA", results.condenser_ua_w_k, "> 0 W/K",
              results.condenser_ua_w_k > 0),
        Check("Rendement thermique", results.thermal_efficiency, "0 < η < 1",
              results.heat_input_w > 0 and results.heat_rejected_w > 0
              and 0 < results.thermal_efficiency < 1),
    ))

    for name, inlet, outlet, reported_ratio in (
        ("Pompe", water_in, pump_out, model.pump.pr.val_SI),
        ("Chaudière", pump_out, steam, model.boiler.pr.val_SI),
        ("Turbine", steam, turbine_out, model.turbine.pr.val_SI),
        ("Condenseur eau", turbine_out, condensate, model.condenser.pr1.val_SI),
        ("Condenseur air", air_in, air_out, model.condenser.pr2.val_SI),
    ):
        checks.append(Check(f"{name} · rapport de pression", reported_ratio,
                            "accord avec p sortie / p entrée à 1e-6 en relatif",
                            isclose(reported_ratio, outlet.p.val_SI / inlet.p.val_SI,
                                    rel_tol=1e-6)))

    for name, inlet, outlet, efficiency, power_w in (
        ("Pompe", water_in, pump_out, model.pump.eta_s.val_SI, results.pump_input_w),
        ("Turbine", steam, turbine_out, model.turbine.eta_s.val_SI, results.turbine_output_w),
    ):
        isentropic_outlet_h = PropsSI(
            "H", "P", outlet.p.val_SI, "S", inlet.s.val_SI, "Water"
        )
        ideal_work = abs(isentropic_outlet_h - inlet.h.val_SI)
        actual_work = abs(outlet.h.val_SI - inlet.h.val_SI)
        numerator, denominator = (
            (ideal_work, actual_work) if name == "Pompe" else (actual_work, ideal_work)
        )
        checks.append(Check(
            f"{name} · rendement isentropique", efficiency,
            "0 < ηₛ ≤ 1, puissance utile > 0 W et accord CoolProp à 1e-6",
            0 < efficiency <= 1 and power_w > 0 and denominator > 0
            and isclose(efficiency, numerator / denominator, abs_tol=1e-6),
        ))
        entropy_w_k = outlet.m.val_SI * outlet.s.val_SI - inlet.m.val_SI * inlet.s.val_SI
        checks.append(Check(f"{name} · production d’entropie", entropy_w_k,
                            f"≥ −{ENTROPY_TOL_W_K:g} W/K",
                            entropy_w_k >= -ENTROPY_TOL_W_K))

    condenser_entropy_w_k = (
        condensate.m.val_SI * condensate.s.val_SI
        - turbine_out.m.val_SI * turbine_out.s.val_SI
        + air_out.m.val_SI * air_out.s.val_SI
        - air_in.m.val_SI * air_in.s.val_SI
    )
    checks.append(Check("Condenseur · production d’entropie", condenser_entropy_w_k,
                        f"≥ −{ENTROPY_TOL_W_K:g} W/K",
                        condenser_entropy_w_k >= -ENTROPY_TOL_W_K))
    return checks
