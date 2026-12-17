from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from tespy_training import optimization as opt


def test_converged_point_can_fail_physical_constraints():
    nominal = opt.evaluate_design(opt.NOMINAL)
    wet = opt.evaluate_design(replace(opt.NOMINAL, live_steam_temperature_c=380))

    assert nominal.admissible
    assert nominal.heat_input_w == pytest.approx(10e6)
    assert wet.converged and not wet.admissible
    assert "Titre sortie turbine" in wet.diagnostic


def test_unconverged_calculation_cannot_reach_selection(monkeypatch):
    network = SimpleNamespace(status=2, solve=lambda mode: None)
    monkeypatch.setattr(opt, "build_rankine", lambda inputs: SimpleNamespace(
        network=network, converged=False
    ))
    row = opt.study_grid([35], [320])
    assert row.loc[0, "solver_status"] == 2
    assert np.isnan(row.loc[0, "eta_thermal"])
    assert opt.pareto_front(row).empty
    assert not opt.epsilon_solutions(row, [600]).loc[0, "solution_found"]


def test_epsilon_solutions_and_pareto_from_calculated_points(tmp_path):
    cases = opt.study_grid([35, 38, 50], [240, 320, 440])
    admissible = opt.admissible_cases(cases)
    front = opt.pareto_front(cases)
    low, high = opt.epsilon_bounds(cases)
    assert len(front) >= 2
    assert low == pytest.approx(admissible.ua_kw_k.min())
    assert front.eta_thermal.iloc[-1] == pytest.approx(admissible.eta_thermal.max())

    epsilons = [low - 0.1, low, (low + high) / 2, high]
    results = opt.epsilon_solutions(cases, epsilons)
    assert not results.loc[0, "solution_found"]
    under_minimum = opt.epsilon_solutions(cases, [low - 0.1])
    assert under_minimum.columns.equals(results.columns)
    assert not under_minimum.loc[0, "solution_found"]
    assert np.isnan(under_minimum.loc[0, "eta_thermal"])
    for _, row in results[results.solution_found].iterrows():
        eligible = admissible.loc[admissible.ua_kw_k <= row.epsilon_kw_k + opt.UA_TOL_KW_K]
        assert row.eta_thermal == pytest.approx(eligible.eta_thermal.max())
        assert row.case_id in front.index
        assert row.approach_slack_k >= 0 and row.vapor_slack >= 0
        assert row.ua_slack_kw_k >= -opt.UA_TOL_KW_K

    limited = opt.admissible_cases(cases, fan_limit_kw=160)
    assert 0 < len(limited) < len(admissible)
    assert limited.fan_kw.max() <= 160
    opt.save_optimization(tmp_path, cases=cases, front=front, results=results)
    assert pd.read_csv(tmp_path / "cases.csv").case_id.is_unique
    assert pd.read_csv(tmp_path / "front.csv").case_id.tolist() == front.index.tolist()
