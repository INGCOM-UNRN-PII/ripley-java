"""Pruebas de contrato CLI para ripley-java y sus satélites."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from ripley_java.cli import (
    app_bishop,
    app_daedalus,
    app_hal,
    app_motoko,
    app_ripley,
    app_spunkmeyer,
)

runner = CliRunner()


@pytest.mark.parametrize(
    "app",
    [app_ripley, app_daedalus, app_spunkmeyer, app_motoko, app_bishop, app_hal],
)
def test_contrato_cli_basico(app):
    res_help = runner.invoke(app, ["-h"])
    assert res_help.exit_code == 0

    res_ver = runner.invoke(app, ["--version"])
    assert res_ver.exit_code == 0

    res_doc = runner.invoke(app, ["doctor", "--json"])
    assert res_doc.exit_code == 0
    datos_doc = json.loads(res_doc.stdout)
    assert datos_doc["ok"] is True
    assert any(c["nombre"] == "python" for c in datos_doc["chequeos"])


def test_check_json_encapsulamiento_y_contratos(tmp_path: Path):
    archivo = tmp_path / "Cuenta.java"
    archivo.write_text(
        'public class Cuenta {\n    public int saldo;\n    public boolean ok(String s) { return s == "a"; }\n}\n',
        encoding="utf-8",
    )

    res_motoko = runner.invoke(app_motoko, ["check", str(archivo), "--json"])
    assert res_motoko.exit_code == 1
    datos_m = json.loads(res_motoko.stdout)
    assert datos_m["ok"] is False
    assert any(h["codigo"] == "MJA001" for h in datos_m["hallazgos"])

    res_bishop = runner.invoke(app_bishop, ["check", str(archivo), "--json"])
    assert res_bishop.exit_code == 0
    datos_b = json.loads(res_bishop.stdout)
    assert any(h["codigo"] == "BJA001" for h in datos_b["hallazgos"])
