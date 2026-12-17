import pytest
from pandas.testing import assert_frame_equal

from tespy_training.offdesign import (
    AIR_FLOW_MAX,
    AIR_FLOW_MIN,
    PRESSURE_TOL_PA,
    Scenario,
    create_reference,
    simulate,
    study_results,
    validate_offdesign,
)
from tespy_training.postprocessing import component_results
from tespy_training.rankine import connection_states, performance, solve_design


@pytest.fixture(scope="module")
def reference(tmp_path_factory):
    path = tmp_path_factory.mktemp("offdesign") / "reference.json"
    result = create_reference(path)
    assert path.is_file()
    return result


@pytest.mark.parametrize("strategy", ["air_constant", "pression_regulee"])
def test_offdesign_with_characteristics_matches_nominal_design(reference, strategy):
    nominal = solve_design()
    result = simulate(reference, Scenario("Nominal", 1.0), strategy)

    assert all(check.passed for check in validate_offdesign(reference, result))
    assert_frame_equal(connection_states(result.model), connection_states(nominal),
                       rtol=1e-6, atol=1e-8)
    assert_frame_equal(component_results(result.model), component_results(nominal),
                       rtol=1e-6, atol=1e-8)
    assert performance(result.model).thermal_efficiency == pytest.approx(
        performance(nominal).thermal_efficiency, rel=1e-6
    )


def test_part_load_changes_characteristics_and_regulated_air_flow(reference):
    scenario = Scenario("Partielle", 0.75)
    fixed = simulate(reference, scenario)
    controlled = simulate(reference, scenario, "pression_regulee")
    table = study_results(reference, [fixed, controlled])

    assert table.admissible.all()
    assert table["Q chaudière [MW]"].tolist() == pytest.approx([7.5, 7.5])
    assert table["p W2 [bar abs.]"].max() < 35
    assert table["η turbine [%]"].max() < 86
    assert table["η pompe [%]"].max() < 80
    assert table["UA [kW/K]"].max() < 454
    assert controlled.control == "consigne atteinte"
    assert abs(table.loc[1, "Écart consigne [Pa]"]) <= PRESSURE_TOL_PA
    assert table.loc[1, "Débit air [kg/s]"] < table.loc[0, "Débit air [kg/s]"]


@pytest.mark.parametrize(
    "scenario, expected_status, expected_flow, pressure_sign",
    [
        (Scenario("Charge basse", 0.50), "butée basse", AIR_FLOW_MIN, -1),
        (Scenario("Temps chaud", 1.0, 30.0), "butée haute", AIR_FLOW_MAX, 1),
    ],
)
def test_controller_returns_and_reports_actuator_saturation(
    reference, scenario, expected_status, expected_flow, pressure_sign
):
    result = simulate(reference, scenario, "pression_regulee")
    row = study_results(reference, [result]).iloc[0]

    assert row.admissible
    assert result.control == expected_status
    assert row["Débit air [kg/s]"] == pytest.approx(expected_flow)
    assert pressure_sign * row["Écart consigne [Pa]"] > PRESSURE_TOL_PA


def test_point_outside_characteristic_range_is_rejected(reference):
    result = simulate(reference, Scenario("Hors domaine", 0.30))
    row = study_results(reference, [result]).iloc[0]

    assert row.convergence
    assert not row.admissible
    assert "Domaine caractéristique" in row.diagnostic
