# Port

- [x] Power flow: Newton (all six MATPOWER 8.1 formulations), fast-decoupled, Gauss-Seidel, implicit Z-bus Gauss, DC (see `pypower8.runpf`)
- [x] Q limit enforcement and ZIP loads as in MATPOWER 8.1 (`pypower8.runpf`, `pypower8.makeSdzip`)
- [x] AC OPF with MIPS 1.5, fast derivatives and Hessian (`pypower8.pipsopf_solver`, `pypower8._acopf`)
- [x] DC OPF with MIPS (`pypower8.dcopf_solver`)
- [x] Read MATPOWER `.m` case files (`pypower8.loadcase`)
- [x] MATPOWER 8.1 test ports and PYPOWER API compatibility tests (`pypower8/_test`)
- [x] Validation against MATPOWER 8.1 and benchmark against PYPOWER 5.1 (`pypower8/_validate`)
- [ ] Rewrite `ext2int`, `int2ext`, `opf_setup`, `opf_model`, and `dcopf_solver` without deep copies and dense intermediates (DC OPF is only about 1.2 times faster than PYPOWER)
- [ ] AC OPF current balance and cartesian voltage formulations (MATPOWER `opf.current_balance`, `opf.v_cartesian`)
- [ ] Continuation power flow (`runcpf`)
- [ ] Test or remove the IPOPT, CPLEX, MOSEK, and Gurobi interfaces

# Adoption

- [ ] Replace `arras._pypower` with `pypower8` in arras (issue to open in arras-energy/arras)
- [ ] First release (version > 0.0.0) for epm
