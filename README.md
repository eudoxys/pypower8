[![Validation](https://github.com/eudoxys/pypower8/actions/workflows/validate.yaml/badge.svg)](https://github.com/eudoxys/pypower8/actions/workflows/validate.yaml)
[![Documentation](https://github.com/eudoxys/pypower8/actions/workflows/deploy-pages.yaml/badge.svg)](https://github.com/eudoxys/pypower8/actions/workflows/deploy-pages.yaml)
[![Coverage](https://img.shields.io/endpoint?url=https%3A%2F%2Fwww.eudoxys.com%2Fpypower8%2Fcoverage%2Fbadge.json)](https://www.eudoxys.com/pypower8/coverage/)

MATPOWER 8.1 power flow and optimal power flow in Python, API-compatible with PYPOWER

`pypower8` is a Python port of the MATPOWER 8.1 power flow and optimal power
flow code. It keeps the module names, function signatures, case format,
options, and result dicts of PYPOWER 5.1.16 (the MATPOWER 5 port), so code
that uses PYPOWER, including the copy vendored in `arras` as
`arras._pypower`, can switch by changing the import prefix. Compared with
PYPOWER 5.1 it adds the MATPOWER 8.1 algorithms (Newton variants with
current balance and cartesian voltages, implicit Z-bus Gauss, ZIP loads,
MIPS 1.5), returns the MATPOWER 8.1 results on the MATPOWER test cases, and
solves faster on the same case data: about 2 to 5 times for Newton power
flow, 10 to 20 times for Gauss-Seidel, and 7 to 30 times for the AC OPF on
the IEEE and MATPOWER cases from 9 to 2383 buses. It also solves AC OPF
cases on which PYPOWER 5.1 stops with an error
(see [`pypower8/_validate/README.md`](pypower8/_validate/README.md)).

# Documentation

See https://www.eudoxys.com/pypower8

# Installation

Install using Eudoxys Package Manager:

    pip install --upgrade git+https://github.com/eudoxys/epm
    epm install pypower8

Install using `pip`:

    pip install git+https://github.com/eudoxys/pypower8

# Replacing PYPOWER

Change the import prefix; no other change is needed:

    # before
    from arras._pypower.runpf import runpf
    # after
    from pypower8.runpf import runpf

The results can differ from PYPOWER 5.1 where MATPOWER 8.1 changed or
fixed behavior; the package documentation lists these differences.

# Maintenance

## Update docs

    make docs

## Run tests

    pip install -e . pytest
    pytest

The tests need no network or credentials and run in about 5 seconds. See
[`pypower8/_test/README.md`](pypower8/_test/README.md).

## Test coverage

    pip install pytest-cov
    pytest --cov --cov-report=html   # report in htmlcov/

CI measures coverage on every push and pull request to `main` (job summary
and `coverage-report` artifact of the Validation workflow). The report for
`main` is published at https://www.eudoxys.com/pypower8/coverage/ and feeds
the Coverage badge above.

## Validate and benchmark

    python -m pypower8._validate.validate_reference
    python -m pypower8._validate.benchmark

The validation compares with MATPOWER 8.1 results stored in
`pypower8/_validate/data` (about 10 s). The benchmark needs PYPOWER 5.1
(`arras` or the `PYPOWER` PyPI package) and takes about 5 minutes. See
[`pypower8/_validate/README.md`](pypower8/_validate/README.md).

# Examples

See [`examples/README.md`](examples/README.md) for a catalog of public
MATPOWER and PYPOWER cases that `pypower8` reads, with download URLs.

## Command line

    pypower8 pf case9 -q

outputs

    case9 pf: converged in 4 iterations, 0.004 s

## Python

    from pypower8.runopf import runopf
    from pypower8.ppoption import ppoption
    from pypower8.case30 import case30

    results = runopf(case30(), ppoption(VERBOSE=0, OUT_ALL=0))
    print(results["success"], round(results["f"], 4), results["raw"]["output"]["iterations"])

outputs

    True 576.8923 15

## DC lines

    import numpy as np
    from pypower8.runopf import runopf
    from pypower8.ppoption import ppoption
    from pypower8.case9 import case9
    from pypower8.toggle_dcline import toggle_dcline
    from pypower8.idx_dcline import PF, PT

    ppc = case9()
    # from bus 2 to bus 9, in service, flow limits 0 to 100 MW, loss 1 MW + 2%
    ppc["dcline"] = np.array([[2, 9, 1, 0, 0, 0, 0, 1, 1, 0, 100, -50, 50, -50, 50, 1, 0.02]])
    ppc = toggle_dcline(ppc, "on")
    results = runopf(ppc, ppoption(VERBOSE=0, OUT_ALL=0))
    print(results["success"], round(results["f"], 2), results["dcline"][:, [PF, PT]].round(2))

outputs

    True 5309.47 [[47.33 45.39]]
