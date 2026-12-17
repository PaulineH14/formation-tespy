"""Execute the training notebooks in independent project kernels."""

import csv
import sys
from pathlib import Path

import nbformat
import pytest
from jupyter_client import KernelManager
from jupyter_client.kernelspec import KernelSpecManager
from nbclient import NotebookClient


@pytest.mark.parametrize(
    "relative_path",
    [
        pytest.param("00_Setup/00_test_installation.ipynb", id="setup"),
        pytest.param("01_Fundamentals/01_fundamentals.ipynb", id="fundamentals-course"),
        pytest.param("01_Fundamentals/01_exercises.ipynb", id="fundamentals-exercises"),
        pytest.param("01_Fundamentals/01_corrections.ipynb", id="fundamentals-corrections"),
        pytest.param("02_Rankine_Design/02_rankine_design.ipynb", id="rankine_design-course"),
        pytest.param("02_Rankine_Design/02_exercises.ipynb", id="rankine_design-exercises"),
        pytest.param("02_Rankine_Design/02_corrections.ipynb", id="rankine_design-corrections"),
        pytest.param("03_Optimization/03_optimization.ipynb", id="optimization-course"),
        pytest.param("03_Optimization/03_exercises.ipynb", id="optimization-exercises"),
        pytest.param("03_Optimization/03_corrections.ipynb", id="optimization-corrections"),
        pytest.param("04_Offdesign/04_offdesign.ipynb", id="offdesign-course"),
        pytest.param("04_Offdesign/04_exercises.ipynb", id="offdesign-exercises"),
        pytest.param("04_Offdesign/04_corrections.ipynb", id="offdesign-corrections"),
    ],
)
def test_notebook_runs_from_a_fresh_kernel(relative_path):
    notebook_path = Path(__file__).resolve().parents[1] / relative_path
    notebook = nbformat.read(notebook_path, as_version=4)
    nbformat.validate(notebook)

    kernel_dir = Path(sys.prefix) / "share" / "jupyter" / "kernels"
    manager = KernelManager(
        kernel_name="python3",
        kernel_spec_manager=KernelSpecManager(kernel_dirs=[str(kernel_dir)]),
    )
    executed = NotebookClient(notebook, km=manager, timeout=120).execute(
        cwd=str(notebook_path.parent)
    )
    if relative_path.startswith("00_Setup/"):
        report = "".join(
            out.text
            for cell in executed.cells
            for out in cell.get("outputs", [])
            if out.output_type == "stream" and out.name == "stdout"
        )
        assert "Installation incomplète" not in report, report
        assert "Installation validée" in report or "Installation utilisable avec avertissements" in report
        results = notebook_path.parents[1] / "outputs" / "setup"
        with (results / "heating.csv").open(encoding="utf-8", newline="") as stream:
            heat_w = float(next(csv.DictReader(stream))["heat_input_w"])
        assert heat_w == pytest.approx(41_810, abs=10)
        assert (results / "heating.png").read_bytes().startswith(b"\x89PNG")
