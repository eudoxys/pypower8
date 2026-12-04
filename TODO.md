# Port

- [x] Power flow: Newton (all six MATPOWER 8.1 formulations), fast-decoupled, Gauss-Seidel, implicit Z-bus Gauss, DC (see `pypower8.runpf`)
- [x] Q limit enforcement and ZIP loads as in MATPOWER 8.1 (`pypower8.runpf`, `pypower8.makeSdzip`)
- [x] AC OPF with MIPS 1.5, fast derivatives and Hessian (`pypower8.pipsopf_solver`, `pypower8._acopf`)
- [x] DC OPF with MIPS (`pypower8.dcopf_solver`)
- [x] Read MATPOWER `.m` case files (`pypower8.loadcase`)
- [x] MATPOWER 8.1 test ports and PYPOWER API compatibility tests (`pypower8/_test`)
- [x] Validation against MATPOWER 8.1 and benchmark against PYPOWER 5.1 (`pypower8/_validate`)
- [x] Speed changes of issue #7: COO linear constraints in `opf_model`, MIPS KKT matrix on a fixed pattern, `copy_case` instead of `deepcopy` in `ext2int`/`int2ext`/`dcopf_solver`, direct `makeB` (`pypower8/_validate/README.md`, section "Speed changes of issue #7")
- [x] DC line extension of MATPOWER 8.1: `add_userfcn`, `remove_userfcn`, `toggle_dcline`, `idx_dcline` (issue #9; `pypower8/_test/test_dcline.py`)
- [ ] Rewrite the rest of `ext2int`, `int2ext`, `opf_setup`, and `dcopf_solver` (PYPOWER 5.1 code)
- [ ] Reuse setup across repeated solves on one topology (issue #7, item 6; needs an API decision, decisions #1 and #9)
- [ ] Optional compiled Gauss-Seidel sweep (issue #7, item 7; conflicts with decision #5)
- [ ] AC OPF current balance and cartesian voltage formulations (MATPOWER `opf.current_balance`, `opf.v_cartesian`)
- [ ] Continuation power flow (`runcpf`)
- [ ] Test or remove the IPOPT, CPLEX, MOSEK, and Gurobi interfaces

# Adoption

- [ ] Replace `arras._pypower` with `pypower8` in arras (issue to open in arras-energy/arras)
- [ ] First release (version > 0.0.0) for epm
