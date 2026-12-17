from dataclasses import replace

import pytest
from pandas.testing import assert_frame_equal

from tespy_training.rankine import (
    RankineInputs,
    build_rankine,
    connection_states,
    performance,
    solve_design,
    solve_offdesign,
)
from tespy_training.validation import minimum_condenser_approach, validate_rankine


@pytest.fixture(scope="module")
def nominal():
    return solve_design()


def assert_valid(model):
    assert not [check for check in validate_rankine(model) if not check.passed]


def test_nominal_balances_and_states(nominal):
    assert_valid(nominal)
    results = performance(nominal)
    assert results.heat_input_w == pytest.approx(10e6)
    assert results.mechanical_net_w == pytest.approx(2.967e6, rel=1e-3)
    assert results.thermal_efficiency == pytest.approx(0.29671, abs=1e-4)
    states = connection_states(nominal)
    assert states.loc["W0", "phase"] == "liquide"
    assert states.loc["W3", "x [-]"] == pytest.approx(0.91406, abs=1e-4)
    assert states["x [-]"].dropna().index.tolist() == ["W3"]
    assert minimum_condenser_approach(nominal, points=1001) == pytest.approx(
        minimum_condenser_approach(nominal), abs=0.02
    )


def test_unsolved_model_is_not_validated():
    model = build_rankine()
    checks = validate_rankine(model)
    assert len(checks) == 1
    assert not checks[0].passed
    with pytest.raises(RuntimeError, match="convergé"):
        performance(model)


def test_tradeoff_at_fixed_heat_input(nominal):
    inputs = RankineInputs()
    points = [solve_design(replace(inputs, air_flow_kg_s=260.0)), nominal,
              solve_design(replace(inputs, air_flow_kg_s=400.0))]
    for point in points:
        assert_valid(point)
        assert performance(point).heat_input_w == pytest.approx(inputs.boiler_heat_w)

    low, middle, high = map(performance, points)
    assert low.thermal_efficiency < middle.thermal_efficiency < high.thermal_efficiency
    assert low.condenser_ua_w_k < middle.condenser_ua_w_k < high.condenser_ua_w_k


def test_offdesign_returns_to_design(nominal):
    offdesign = solve_offdesign(RankineInputs(), nominal.network.save())
    assert_valid(offdesign)
    assert_frame_equal(connection_states(offdesign), connection_states(nominal),
                       rtol=1e-6, atol=1e-8)
    assert performance(offdesign).mechanical_net_w == pytest.approx(
        performance(nominal).mechanical_net_w, rel=1e-6
    )


@pytest.mark.parametrize("load", [0.75, 0.50])
def test_offdesign_part_load(nominal, load):
    inputs = RankineInputs(boiler_heat_w=10e6 * load)
    offdesign = solve_offdesign(inputs, nominal.network.save())

    assert_valid(offdesign)
    assert performance(offdesign).heat_input_w == pytest.approx(inputs.boiler_heat_w)
    assert performance(offdesign).condenser_ua_w_k == pytest.approx(
        performance(nominal).condenser_ua_w_k
    )
    assert offdesign.connections["W2"].p.val_SI < nominal.connections["W2"].p.val_SI
    assert performance(offdesign).mechanical_net_w < performance(nominal).mechanical_net_w


def test_offdesign_warmer_air_increases_condensing_pressure(nominal):
    warmer = solve_offdesign(RankineInputs(air_temperature_c=30.0), nominal.network.save())

    assert_valid(warmer)
    assert warmer.connections["W3"].p.val_SI > nominal.connections["W3"].p.val_SI
    assert performance(warmer).mechanical_net_w < performance(nominal).mechanical_net_w
