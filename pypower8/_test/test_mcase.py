"""MATPOWER `.m` reader: statements that change the data after the matrices

MATPOWER 8.1 distribution cases (`case33bw`, `case69`, `case85`, ...)
convert loads from kW to MW and branch impedances from ohms to per unit
after the matrices; `case15nbr` and `case18nbr` derive reactive loads from a
power factor; `case8387pegase` has an `if fixed ... end` block.
"""

import numpy as np
import pytest

from pypower8._mcase import load_m
from pypower8.loadcase import loadcase
from pypower8.runpf import runpf
from pypower8.ppoption import ppoption
from pypower8.idx_bus import PD, QD
from pypower8.idx_gen import PMIN, PMAX, PG
from pypower8.idx_brch import BR_R, BR_X

HEAD = """function mpc = tcase
%% MATPOWER Case Format : Version 2
mpc.version = '2';
mpc.baseMVA = 10;
mpc.bus = [ %% (Pd and Qd in kW & kVAr here, converted below)
	1	3	0	0	0	0	1	1	0	12.66	1	1	1;
	2	1	100	60	0	0	1	1	0	12.66	1	1.1	0.9;
	3	1	90	40	0	0	1	1	0	12.66	1	1.1	0.9;
];
mpc.gen = [
	1	0	0	10	-10	1	100	1	10	0	0	0	0	0	0	0	0	0	0	0	0;
	2	0.05	0	Inf	-Inf	1	100	1	Inf	-Inf	0	0	0	0	0	0	0	0	0	0	0;
];
mpc.branch = [  %% (r and x specified in ohms here, converted to p.u. below)
	1	2	0.0922	0.0470	0	0	0	0	0	0	1	-360	360;
	2	3	0.4930	0.2511	0	0	0	0	0	0	1	-360	360;
];
"""

CONVERT = """
%% convert branch impedances from Ohms to p.u.
[PQ, PV, REF, NONE, BUS_I, BUS_TYPE, PD, QD, GS, BS, BUS_AREA, VM, ...
    VA, BASE_KV, ZONE, VMAX, VMIN, LAM_P, LAM_Q, MU_VMAX, MU_VMIN] = idx_bus;
[F_BUS, T_BUS, BR_R, BR_X, BR_B, RATE_A, RATE_B, RATE_C, ...
    TAP, SHIFT, BR_STATUS, PF, QF, PT, QT, MU_SF, MU_ST, ...
    ANGMIN, ANGMAX, MU_ANGMIN, MU_ANGMAX] = idx_brch;
Vbase = mpc.bus(1, BASE_KV) * 1e3;      %% in Volts
Sbase = mpc.baseMVA * 1e6;              %% in VA
mpc.branch(:, [BR_R BR_X]) = mpc.branch(:, [BR_R BR_X]) / (Vbase^2 / Sbase);

%% convert loads from kW to MW
mpc.bus(:, [PD, QD]) = mpc.bus(:, [PD, QD]) / 1e3;
"""

def _write(tmp_path, text):
    path = tmp_path / "tcase.m"
    path.write_text(text)
    return str(path)

def test_unit_conversions(tmp_path):
    """kW to MW and ohms to per unit, as in case33bw"""
    case = load_m(_write(tmp_path, HEAD + CONVERT))
    zbase = 12.66e3**2 / 10e6
    np.testing.assert_allclose(case["bus"][:, PD], [0, 0.1, 0.09])
    np.testing.assert_allclose(case["bus"][:, QD], [0, 0.06, 0.04])
    np.testing.assert_allclose(case["branch"][:, BR_R], np.array([0.0922, 0.4930]) / zbase)
    np.testing.assert_allclose(case["branch"][:, BR_X], np.array([0.0470, 0.2511]) / zbase)

def test_converted_case_solves(tmp_path):
    """The converted case solves by Newton in a few iterations"""
    ppc = loadcase(_write(tmp_path, HEAD + CONVERT))
    result = runpf(ppc, ppoption(VERBOSE=0, OUT_ALL=0))[0]
    assert result["success"]
    assert result["iterations"] <= 4

def test_power_factor(tmp_path):
    """Reactive load from a power factor, as in case15nbr"""
    text = HEAD + """
[PQ, PV, REF, NONE, BUS_I, BUS_TYPE, PD, QD] = idx_bus;
pf = 0.85;
mpc.bus(:, QD) = mpc.bus(:, PD) * sin(acos(pf));
mpc.bus(:, PD) = mpc.bus(:, PD) * pf;
"""
    case = load_m(_write(tmp_path, text))
    np.testing.assert_allclose(case["bus"][:, PD], [0, 85, 76.5])
    np.testing.assert_allclose(case["bus"][:, QD], np.array([0, 100, 90]) * np.sqrt(1 - 0.85**2))

@pytest.mark.parametrize("fixed", [0, 1])
def test_if_block(tmp_path, fixed):
    """`if fixed ... end` with find and isinf, as in case8387pegase"""
    text = HEAD + f"""
fixed = {fixed};
if fixed
    [GEN_BUS, PG, QG, QMAX, QMIN, VG, MBASE, GEN_STATUS, PMAX, PMIN] = idx_gen;
    k = find(   isinf(mpc.gen(:, QMIN)) & ...
                isinf(mpc.gen(:, PMAX))  );
    mpc.gen(k, PMIN) = mpc.gen(k, PG);
    mpc.gen(k, PMAX) = mpc.gen(k, PG);
else
    mpc.baseMVA = 100;
end
"""
    case = load_m(_write(tmp_path, text))
    if fixed:
        assert case["baseMVA"] == 10
        assert case["gen"][1, PMIN] == case["gen"][1, PMAX] == case["gen"][1, PG] == 0.05
        assert case["gen"][0, PMAX] == 10
    else:
        assert case["baseMVA"] == 100
        assert np.isinf(case["gen"][1, PMAX])

def test_unsupported_change_is_refused(tmp_path):
    """A change to the data that the reader cannot apply raises"""
    text = HEAD + """
for k = 1:3
    mpc.bus(k, 3) = 0;
end
"""
    with pytest.raises(ValueError, match="unsupported statement"):
        load_m(_write(tmp_path, text))
    text = HEAD + "mpc.bus(:, 3) = myscale(mpc.bus(:, 3));\n"
    with pytest.raises(ValueError, match="unsupported statement"):
        load_m(_write(tmp_path, text))

def test_extra_fields_ignored(tmp_path):
    """Nested and computed extra fields are not data and are skipped"""
    text = HEAD + """
mpc.reserves.zones = [1 1 1];
mpc.xbus = zeros(3, 3);  mpc.xbus(:) = 1:9;
mpc.xrows = [mpc.xbus(:, 1:2); -ones(2, 2)];
disp('done');
"""
    case = load_m(_write(tmp_path, text))
    assert case["bus"].shape == (3, 13)
    assert "reserves" not in case and "xrows" not in case
