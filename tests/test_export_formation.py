import json
from pathlib import Path
import re
import runpy
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
exporter = runpy.run_path(str(ROOT / "scripts/export_formation.py"))
export = exporter["export"]
full_url = exporter["FULL_REMOTE"]
participant_url = "https://git.example.org/formation/tespy-participant.git"


def test_participant_export_has_no_corrections_or_history(tmp_path):
    target = tmp_path / "Formation été"
    export("participant", target, participant_url=participant_url)

    notebooks = list(target.glob("0*/*.ipynb"))
    assert len(notebooks) == 9
    assert not list(target.glob("**/*_corrections.ipynb"))
    assert not (target / ".git").exists()
    assert list(target.rglob("*.md")) == [target / "README.md"]
    assert not (target / "outputs").exists()

    readme = (target / "README.md").read_text(encoding="utf-8")
    assert readme.count(f"git clone {participant_url}") == 1
    assert full_url not in readme
    assert "git clone URL_DU_DEPOT_PARTICIPANT" not in readme
    assert "Pour le formateur" not in readme
    assert "_corrections.ipynb" not in readme
    assert readme.count("Remis par le formateur") == 4
    markdown_sources = [(target / "README.md", readme)]
    for path in notebooks:
        book = json.loads(path.read_text(encoding="utf-8"))
        for cell in book["cells"]:
            if cell["cell_type"] == "code":
                assert cell["outputs"] == []
                assert cell["execution_count"] is None
            elif cell["cell_type"] == "markdown":
                source = "".join(cell["source"])
                assert "_corrections.ipynb" not in source
                markdown_sources.append((path, source))
    for path, source in markdown_sources:
        for link in re.findall(r"\]\(([^)]+)\)", source):
            if not link.startswith("#") and "://" not in link:
                assert (path.parent / link.split("#", 1)[0]).exists(), (path, link)


def test_archives_keep_roles_separate_and_refuse_overwrite(tmp_path):
    with pytest.raises(ValueError):
        export("participant", tmp_path / "invalid", participant_url=full_url)

    participant = tmp_path / "participant.zip"
    trainer = tmp_path / "formateur.zip"
    export("participant", participant, archive=True)
    export("formateur", trainer, archive=True)
    with ZipFile(participant) as zip_file:
        readme = zip_file.read("formation-TESPy-participant/README.md").decode()
        assert full_url not in readme
        assert "git clone URL_DU_DEPOT_PARTICIPANT formation-TESPy" in readme
    with ZipFile(trainer) as zip_file:
        names = zip_file.namelist()
        assert [name for name in names if name.endswith(".md")] == [
            "formation-TESPy-formateur/README.md"
        ]
        readme = zip_file.read("formation-TESPy-formateur/README.md").decode()
        assert f"git clone {full_url} formation-TESPy" in readme
        assert sum(name.endswith("_corrections.ipynb") for name in names) == 4
        assert not any("/.git/" in name or "/.venv/" in name for name in names)

    with pytest.raises(FileExistsError):
        export("formateur", trainer, archive=True)
