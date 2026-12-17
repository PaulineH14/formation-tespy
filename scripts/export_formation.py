"""Exporter les fichiers de formation depuis l'arbre de travail, sans historique Git."""

import argparse
import json
from pathlib import Path
import re
import shutil
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
FULL_REMOTE = "https://git.neext.engineering/Rattata/formation-TESPy.git"
COURSES = {
    "01_Fundamentals": "01_fundamentals",
    "02_Rankine_Design": "02_rankine_design",
    "03_Optimization": "03_optimization",
    "04_Offdesign": "04_offdesign",
}
COMMON_FILES = [
    ".gitignore", ".vscode/extensions.json", ".vscode/settings.json",
    "README.md", "requirements.txt",
    "00_Setup/00_test_installation.ipynb",
    "assets/diagrams/rankine_process.svg",
    *[f"src/tespy_training/{name}.py" for name in (
        "__init__", "rankine", "validation", "postprocessing", "visualization",
        "offdesign", "optimization",
    )],
]
TRAINER_FILES = [
    "pytest.ini", "scripts/export_formation.py",
    *[f"tests/{name}.py" for name in (
        "test_offdesign", "test_optimization", "test_rankine", "test_setup_notebook",
        "test_export_formation",
    )],
]
CORRECTION_LINK = re.compile(r"\[([^\]\n]+)\]\((?:[^/\s)]+/)*\d{2}_corrections\.ipynb\)")


def export_paths(profile):
    paths = [Path(name) for name in COMMON_FILES]
    for folder, course in COURSES.items():
        prefix = folder[:2]
        paths.extend(Path(folder, name) for name in
                     (f"{course}.ipynb", f"{prefix}_exercises.ipynb"))
        if profile == "formateur":
            paths.append(Path(folder, f"{prefix}_corrections.ipynb"))
    if profile == "formateur":
        paths.extend(Path(name) for name in TRAINER_FILES)
    return paths


def participant_text(path, content, participant_url):
    content = re.sub(r"(?ms)^<!-- FORMATEUR:DEBUT -->\n.*?^<!-- FORMATEUR:FIN -->\n", "", content)
    if path == Path("README.md"):
        content = content.replace(FULL_REMOTE, participant_url or "URL_DU_DEPOT_PARTICIPANT")
        return CORRECTION_LINK.sub("Remis par le formateur", content)
    return CORRECTION_LINK.sub(r"\1 remis par le formateur", content)


def file_content(path, profile, participant_url):
    source = ROOT / path
    if not source.is_file() or source.resolve() != source:
        raise ValueError(f"Fichier absent ou lien symbolique : {path}")
    if profile == "formateur":
        return source.read_bytes()
    if path.suffix == ".ipynb":
        notebook = json.loads(source.read_text(encoding="utf-8"))
        for cell in notebook["cells"]:
            if cell["cell_type"] == "code":
                cell["outputs"] = []
                cell["execution_count"] = None
            elif cell["cell_type"] == "markdown":
                cell["source"] = participant_text(
                    path, "".join(cell["source"]), participant_url
                ).splitlines(keepends=True)
        return (json.dumps(notebook, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
    if path.suffix == ".md":
        return participant_text(path, source.read_text(encoding="utf-8"), participant_url).encode("utf-8")
    return source.read_bytes()


def export(profile, destination, archive=False, participant_url=None):
    if participant_url is not None:
        if (profile != "participant" or participant_url == FULL_REMOTE
                or not re.fullmatch(r"https://[A-Za-z0-9.-]+/[A-Za-z0-9/_.-]+\.git", participant_url)):
            raise ValueError("Indiquer une URL HTTPS de dépôt participant distinct, sans identifiant.")

    files = [(path, file_content(path, profile, participant_url)) for path in export_paths(profile)]
    destination = Path(destination)
    if archive:
        stream = destination.open("xb")
        try:
            with stream, ZipFile(stream, "w", compression=ZIP_DEFLATED) as output:
                for path, data in files:
                    output.writestr(f"formation-TESPy-{profile}/{path.as_posix()}", data)
        except BaseException:
            destination.unlink()
            raise
    else:
        destination.mkdir()
        try:
            for path, data in files:
                target = destination / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        except BaseException:
            shutil.rmtree(destination)
            raise
    return len(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profil", choices=("participant", "formateur"))
    parser.add_argument("destination", type=Path, help="Dossier ou ZIP à créer, avec parent existant.")
    parser.add_argument("--format", choices=("dossier", "zip"), default="dossier")
    parser.add_argument("--url-participant", help="URL HTTPS du dépôt participant, si disponible.")
    args = parser.parse_args()
    try:
        count = export(args.profil, args.destination, args.format == "zip", args.url_participant)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Export impossible · {error}\n")
    print(f"{count} fichiers exportés vers {args.destination}.")


if __name__ == "__main__":
    main()
