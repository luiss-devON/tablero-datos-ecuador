"""requirements.txt (despliegue) debe declarar lo mismo que pyproject.toml."""

import tomllib
from pathlib import Path

RAIZ = Path(__file__).parents[1]


def test_requirements_coincide_con_pyproject():
    proyecto = tomllib.loads((RAIZ / "pyproject.toml").read_text(encoding="utf-8"))
    lineas = (RAIZ / "requirements.txt").read_text(encoding="utf-8").splitlines()
    requisitos = [linea.strip() for linea in lineas if linea.strip() and not linea.startswith("#")]
    assert sorted(requisitos) == sorted(proyecto["project"]["dependencies"])
