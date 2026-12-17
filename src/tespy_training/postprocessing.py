"""Tableau des résultats par composant du cycle de Rankine."""

import pandas as pd

from .rankine import RankineModel


def component_results(model: RankineModel) -> pd.DataFrame:
    if not model.converged:
        raise RuntimeError("Le réseau doit avoir convergé pour lire les composants.")

    pump, boiler, turbine, condenser = model.pump, model.boiler, model.turbine, model.condenser
    air_in, air_out = (model.connections[label] for label in ("A1", "A2"))
    air_heat_kw = air_in.m.val_SI * (air_out.h.val_SI - air_in.h.val_SI) / 1e3
    rows = [
        ("Pompe", None, pump.P.val_SI / 1e3, pump.eta_s.val_SI,
         pump.pr.val_SI, pump.dp.val_SI / 1e3, None, None, None),
        ("Chaudière", boiler.Q.val_SI / 1e3, None, None,
         boiler.pr.val_SI, boiler.dp.val_SI / 1e3, None, None, None),
        ("Turbine", None, turbine.P.val_SI / 1e3, turbine.eta_s.val_SI,
         turbine.pr.val_SI, turbine.dp.val_SI / 1e3, None, None, None),
        ("Condenseur · eau", condenser.Q.val_SI / 1e3, None, None,
         condenser.pr1.val_SI, condenser.dp1.val_SI / 1e3, condenser.ttd_u.val_SI,
         condenser.ttd_l.val_SI, condenser.UA.val_SI / 1e3),
        ("Condenseur · air", air_heat_kw, None, None,
         condenser.pr2.val_SI, condenser.dp2.val_SI / 1e3, None, None, None),
        ("Fermeture du cycle", None, None, None, 1.0, 0.0, None, None, None),
    ]
    return pd.DataFrame(rows, columns=[
        "composant", "Q [kW]", "P [kW]", "η isentropique [-]", "p sortie / p entrée [-]",
        "Δp [kPa]", "Approche haute [K]", "Approche basse [K]", "UA [kW/K]",
    ]).set_index("composant")
