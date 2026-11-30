"""Fast tests of the package import and command line interface"""

import pytest

import pypower8
from pypower8.cli import main

def test_version():
    """The package reports a version string"""
    assert isinstance(pypower8.__version__,str) and pypower8.__version__

@pytest.mark.parametrize("option",["--help","--version"])
def test_info_options(option,capsys):
    """`--help` and `--version` print to stdout and exit with code 0"""
    with pytest.raises(SystemExit) as err:
        main([option])
    assert err.value.code == 0
    assert capsys.readouterr().out

def test_bad_command():
    """An unknown command exits with a nonzero code"""
    with pytest.raises(SystemExit) as err:
        main(["no-such-command"])
    assert err.value.code != 0

def test_pf_quiet(capsys):
    """`pf case9 -q` converges and prints a one-line summary"""
    assert main(["pf", "case9", "-q"]) == 0
    assert "case9 pf: converged in 4 iterations" in capsys.readouterr().out

def test_opf_option(capsys):
    """`opf` accepts ppoption values with `-O`"""
    assert main(["opf", "case30", "-q", "-O", "OPF_FLOW_LIM=1"]) == 0
    assert "f = 574.517" in capsys.readouterr().out

def test_report_file(tmp_path, capsys):
    """`-o` writes the MATPOWER report to a file"""
    out = tmp_path / "case14.txt"
    assert main(["dcpf", "case14", "-o", str(out)]) == 0
    assert "Converged" in capsys.readouterr().out
    assert "Bus Data" in out.read_text()

def test_bad_case(capsys):
    """An unknown case prints an error and returns 1"""
    assert main(["pf", "no_such_case"]) == 1
    assert "not found" in capsys.readouterr().err

def test_bad_option(capsys):
    """An option without `=` prints an error and returns 1"""
    assert main(["pf", "case9", "-O", "PF_ALG"]) == 1
    assert "NAME=VALUE" in capsys.readouterr().err
