"""Pruebas unitarias y de CLI para ripley-java y sus satélites."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from ripley_java import __version__, cli
from ripley_java.analizadores import traducir_stacktrace_java

runner = CliRunner()


def test_contrato_version_y_doctor_todos_los_comandos():
    apps = [
        ("ripley-java", cli.app_ripley),
        ("daedalus-java", cli.app_daedalus),
        ("hal-java", cli.app_hal),
        ("spunkmeyer-java", cli.app_spunkmeyer),
        ("motoko-java", cli.app_motoko),
        ("bishop-java", cli.app_bishop),
    ]
    for nombre, app in apps:
        res_v = runner.invoke(app, ["--version"])
        assert res_v.exit_code == 0, res_v.output
        assert f"{nombre} {__version__}" in res_v.output

        res_doc = runner.invoke(app, ["doctor", "--json"])
        assert res_doc.exit_code == 0, res_doc.output
        datos = json.loads(res_doc.output)
        assert datos["herramienta"] == nombre
        assert datos["ok"] is True


def test_check_json_encapsulamiento_contratos_y_complejidad(tmp_path: Path):
    archivo = tmp_path / "Cuenta.java"
    archivo.write_text(
        "public class Cuenta {\n"
        "    public int saldo;\n"
        "    public void procesar(String s, int a, int b, int c, int d, int e, int f, int g, int h, int i, int j, int k) {\n"
        '        if (s == "ok") {\n'
        "            try {\n"
        "                if (a > 0 && b > 0 && c > 0 && d > 0 && e > 0) {}\n"
        "                if (f > 0 || g > 0 || h > 0 || i > 0 || j > 0 || k > 0) {}\n"
        "            } catch (Exception ex) {}\n"
        "        }\n"
        "    }\n"
        "}\n",
        encoding="utf-8",
    )

    res_mot = runner.invoke(cli.app_motoko, ["check", str(archivo), "--json"])
    assert res_mot.exit_code == 1
    assert json.loads(res_mot.output)["hallazgos"][0]["codigo"] == "MJA001"

    res_bis = runner.invoke(cli.app_bishop, ["check", str(archivo), "--json"])
    assert res_bis.exit_code == 0
    assert json.loads(res_bis.output)["hallazgos"][0]["codigo"] == "BJA001"

    res_spu = runner.invoke(cli.app_spunkmeyer, ["check", str(archivo), "--json"])
    assert res_spu.exit_code == 0
    codigos_spu = {h["codigo"] for h in json.loads(res_spu.output)["hallazgos"]}
    assert codigos_spu == {"SJA001", "SJA002"}

    res_rip = runner.invoke(cli.app_ripley, ["check", str(archivo), "--json"])
    assert res_rip.exit_code == 1
    codigos_rip = {h["codigo"] for h in json.loads(res_rip.output)["hallazgos"]}
    assert {"MJA001", "BJA001", "SJA001", "SJA002"}.issubset(codigos_rip)


def test_daedalus_balance_llaves_y_hal_stacktrace(tmp_path: Path):
    roto = tmp_path / "Roto.java"
    roto.write_text("public class Roto {\n    void f() {\n}\n", encoding="utf-8")
    res_dae = runner.invoke(cli.app_daedalus, ["check", str(roto), "--json"])
    assert res_dae.exit_code == 1
    assert json.loads(res_dae.output)["hallazgos"][0]["codigo"] == "DJA001"

    traza = tmp_path / "trace.txt"
    traza.write_text(
        "Exception in thread \"main\" java.lang.NullPointerException: Cannot invoke\n"
        "\tat com.unrn.App.main(App.java:19)\n",
        encoding="utf-8",
    )
    res_hal = runner.invoke(cli.app_hal, ["check", str(traza), "--json"])
    assert res_hal.exit_code == 1
    datos = json.loads(res_hal.output)
    assert datos["hallazgos"][0]["codigo"] == "HJA001"
    assert datos["hallazgos"][0]["linea"] == 19
    assert "null" in datos["hallazgos"][0]["mensaje"]
    assert traducir_stacktrace_java("") == []
