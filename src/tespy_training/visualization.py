"""Diagrammes d’états du cycle de Rankine (cas à eau pure)."""

import matplotlib.pyplot as plt
import numpy as np
from CoolProp.CoolProp import PropsSI
from matplotlib.figure import Figure

from .rankine import RankineModel, connection_states


def plot_rankine_states(model: RankineModel) -> Figure:
    """Tracer les états TESPy et le dôme d’eau saturée calculé avec CoolProp."""
    states = connection_states(model)
    states = states.loc[["W0", "W1", "W2", "W3", "W4"]]
    saturation_pressure_pa = np.geomspace(3e3, 0.9999 * PropsSI("PCRIT", "Water"), 300)
    saturation_temperature_c = (
        PropsSI("T", "P", saturation_pressure_pa, "Q", 0, "Water") - 273.15
    )
    figure, (ts, ph) = plt.subplots(1, 2, figsize=(10, 4.7), layout="constrained")

    for quality, label in ((0, "Eau saturée"), (1, None)):
        saturation_entropy = PropsSI("S", "P", saturation_pressure_pa, "Q", quality, "Water")
        saturation_enthalpy = PropsSI("H", "P", saturation_pressure_pa, "Q", quality, "Water")
        ts.plot(saturation_entropy / 1000, saturation_temperature_c, color="#65747f",
                linewidth=1.25, label=label)
        ph.plot(saturation_enthalpy / 1000, saturation_pressure_pa / 1e5, color="#65747f",
                linewidth=1.25, label=label)

    diagrams = (
        (ts, "s [kJ/(kg K)]", "T [°C]", ((8, -14), (8, 9), (-26, 6), (7, -5))),
        (ph, "h [kJ/kg]", "p abs. [bar]", ((8, -11), (8, 5), (-26, 7), (7, -5))),
    )
    for axis, x, y, offsets in diagrams:
        axis.plot(states[x], states[y], linestyle="--", linewidth=1.25, marker="o",
                  color="#006d77", markersize=4, label="États TESPy")
        for state, name, offset in zip(states.index[:4], ("W0 / W4", "W1", "W2", "W3"), offsets):
            axis.annotate(name, (states.loc[state, x], states.loc[state, y]),
                          xytext=offset, textcoords="offset points", fontsize=9)
        axis.set(xlabel=x, ylabel=y)
        axis.grid(alpha=0.24)
        axis.legend(loc="upper left")

    ts.set_title("Température – entropie")
    ph.set_title("Pression – enthalpie")
    ph.set_yscale("log")
    return figure


def plot_pareto_study(cases, front, selected) -> Figure:
    """Montrer les rejets, les points admissibles et les solutions ε."""
    figure, axis = plt.subplots(figsize=(8.2, 4.8), layout="constrained")
    rejects = cases.loc[~cases["admissible"] & cases["converged"]]
    dominated = cases.loc[cases["admissible"] & ~cases.index.isin(front.index)]
    axis.scatter(rejects["ua_kw_k"], 100 * rejects["eta_thermal"], marker="x",
                 color="#a3452b", alpha=0.75, label="Convergés, hors critères")
    axis.scatter(dominated["ua_kw_k"], 100 * dominated["eta_thermal"], marker=".",
                 color="#707986", alpha=0.75, label="Admissibles dominés")
    axis.plot(front["ua_kw_k"], 100 * front["eta_thermal"], "--o", color="#006d77",
              linewidth=1.15, markersize=4, label="Front non dominé du maillage")
    axis.scatter(selected["ua_kw_k"], 100 * selected["eta_thermal"], marker="s",
                 s=63, facecolors="none", edgecolors="#172f35", label="Solutions ε")
    axis.set(xlabel="Conductance du condenseur UA [kW/K]", ylabel="Rendement thermique [%]")
    axis.grid(alpha=0.25)
    axis.legend()
    return figure
