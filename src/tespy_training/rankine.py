"""Cycle de Rankine fictif à eau, refroidi par air."""

from dataclasses import dataclass

import pandas as pd
from tespy.components import (
    Condenser,
    CycleCloser,
    Pump,
    SimpleHeatExchanger,
    Sink,
    Source,
    Turbine,
)
from tespy.connections import Connection
from tespy.networks import Network


@dataclass(frozen=True)
class RankineInputs:
    """Spécifications pédagogiques nominales, pressions absolues."""

    boiler_heat_w: float = 10e6
    live_steam_pressure_bar: float = 35.0
    live_steam_temperature_c: float = 440.0
    air_flow_kg_s: float = 320.0
    air_temperature_c: float = 20.0
    air_pressure_bar: float = 1.01325
    pump_efficiency: float = 0.80
    turbine_efficiency: float = 0.86
    boiler_pressure_ratio: float = 0.96
    condenser_water_pressure_ratio: float = 0.99
    condenser_air_pressure_ratio: float = 0.997
    condenser_upper_approach_k: float = 8.0
    condensate_subcooling_k: float = 3.0


@dataclass
class RankineModel:
    network: Network
    pump: Pump
    boiler: SimpleHeatExchanger
    turbine: Turbine
    condenser: Condenser
    connections: dict[str, Connection]

    @property
    def converged(self) -> bool:
        """TESPy ne définit la convergence qu’après le premier calcul."""
        return getattr(self.network, "converged", False)


@dataclass(frozen=True)
class RankinePerformance:
    heat_input_w: float
    heat_rejected_w: float
    turbine_output_w: float
    pump_input_w: float
    mechanical_net_w: float
    thermal_efficiency: float
    condenser_ua_w_k: float


def build_rankine(inputs: RankineInputs = RankineInputs()) -> RankineModel:
    """Construire le réseau et poser ses spécifications Design et Offdesign."""
    network = Network(iterinfo=False)
    network.units.set_defaults(
        pressure="bar", temperature="degC", heat="W"
    )

    closer = CycleCloser("cycle closer")
    pump = Pump("pump")
    boiler = SimpleHeatExchanger("boiler")
    turbine = Turbine("turbine")
    condenser = Condenser("condenser")
    ambient = Source("ambient air")
    exhaust = Sink("exhaust air")

    connections = {
        "W0": Connection(closer, "out1", pump, "in1", label="W0"),
        "W1": Connection(pump, "out1", boiler, "in1", label="W1"),
        "W2": Connection(boiler, "out1", turbine, "in1", label="W2"),
        "W3": Connection(turbine, "out1", condenser, "in1", label="W3"),
        "W4": Connection(condenser, "out1", closer, "in1", label="W4"),
        "A1": Connection(ambient, "out1", condenser, "in2", label="A1"),
        "A2": Connection(condenser, "out2", exhaust, "in1", label="A2"),
    }
    network.add_conns(*connections.values())
    connections["W0"].set_attr(fluid={"water": 1})
    connections["W2"].set_attr(
        p=inputs.live_steam_pressure_bar,
        T=inputs.live_steam_temperature_c,
        design=["p"],
    )
    connections["W4"].set_attr(td_bubble=inputs.condensate_subcooling_k)
    connections["A1"].set_attr(
        fluid={"air": 1},
        m=inputs.air_flow_kg_s,
        p=inputs.air_pressure_bar,
        T=inputs.air_temperature_c,
    )

    pump.set_attr(eta_s=inputs.pump_efficiency)
    boiler.set_attr(pr=inputs.boiler_pressure_ratio, Q=inputs.boiler_heat_w)
    turbine.set_attr(eta_s=inputs.turbine_efficiency, offdesign=["cone"])
    condenser.set_attr(
        pr1=inputs.condenser_water_pressure_ratio,
        pr2=inputs.condenser_air_pressure_ratio,
        ttd_u=inputs.condenser_upper_approach_k,
        subcooling=True,
        design=["pr1", "pr2", "ttd_u"],
        offdesign=["zeta1_d4", "zeta2_d4", "UA"],
    )
    return RankineModel(network, pump, boiler, turbine, condenser, connections)


def solve_design(inputs: RankineInputs = RankineInputs()) -> RankineModel:
    model = build_rankine(inputs)
    model.network.solve("design")
    return model


def solve_offdesign(inputs: RankineInputs, design_state: dict) -> RankineModel:
    """Résoudre un cas d'exploitation initialisé avec le Design de référence."""
    model = build_rankine(inputs)
    model.network.solve("offdesign", design_path=design_state, init_path=design_state)
    return model


def performance(model: RankineModel) -> RankinePerformance:
    if not model.converged:
        raise RuntimeError("Le réseau doit avoir convergé pour calculer les performances.")

    heat_input_w = model.boiler.Q.val_SI
    turbine_output_w = -model.turbine.P.val_SI
    pump_input_w = model.pump.P.val_SI
    mechanical_net_w = turbine_output_w - pump_input_w
    return RankinePerformance(
        heat_input_w,
        -model.condenser.Q.val_SI,
        turbine_output_w,
        pump_input_w,
        mechanical_net_w,
        mechanical_net_w / heat_input_w,
        model.condenser.UA.val_SI,
    )


def connection_states(model: RankineModel) -> pd.DataFrame:
    if not model.converged:
        raise RuntimeError("Le réseau doit avoir convergé pour lire les états.")

    phase_labels = {"l": "liquide", "g": "gaz", "tp": "diphasique"}
    rows = []
    for label, conn in model.connections.items():
        rows.append({
            "état": label,
            "fluide": "eau" if label.startswith("W") else "air",
            "composition massique": ", ".join(
                f"{fluid} {fraction:.1%}" for fluid, fraction in conn.fluid.val.items()
                if fraction > 0
            ),
            "m [kg/s]": conn.m.val_SI,
            "p abs. [bar]": conn.p.val_SI / 1e5,
            "T [°C]": conn.T.val_SI - 273.15,
            "h [kJ/kg]": conn.h.val_SI / 1e3,
            "s [kJ/(kg K)]": conn.s.val_SI / 1e3,
            "v [m³/kg]": conn.vol.val_SI,
            "phase": phase_labels.get(conn.phase.val, conn.phase.val),
            "x [-]": conn.x.val_SI if conn.phase.val == "tp" else float("nan"),
        })
    return pd.DataFrame(rows).set_index("état")
