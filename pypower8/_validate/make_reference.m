% make_reference.m - write MATPOWER 8.1 reference results for pypower8
%
% Run with GNU Octave from this folder, with MATPOWER 8.1 installed:
%
%   octave-cli --eval "addpath(genpath('/path/to/matpower8.1')); make_reference"
%
% Writes data/matpower81_<case>_<run>.csv with one row per bus, gen, and
% branch value, and data/matpower81_summary.csv with success flags,
% iterations, objective values, and solve times.
cases = {'case4gs','case6ww','case9','case14','case24_ieee_rts','case30', ...
         'case_ieee30','case39','case57','case89pegase','case118','case300', ...
         'case1354pegase','case2383wp'};
runs = {'pf_nr','pf_fdxb','pf_fdbx','pf_gs','pf_dc','pf_nr_qlim','opf_ac','opf_dc'};
define_constants;
sum_fd = fopen('data/matpower81_summary.csv', 'w');
fprintf(sum_fd, 'case,run,success,iterations,f,et_s\n');
for c = 1:length(cases)
  for r = 1:length(runs)
    name = cases{c}; run = runs{r};
    mpc = loadcase(name);
    nb = size(mpc.bus, 1);
    if strcmp(run, 'pf_gs') && nb > 300
      continue;   % Gauss-Seidel does not converge on the large cases
    end
    if strncmp(run, 'opf', 3) && ~isfield(mpc, 'gencost')
      continue;
    end
    mpopt = mpoption('verbose', 0, 'out.all', 0);
    switch run
      case 'pf_nr',      mpopt = mpoption(mpopt, 'pf.alg', 'NR');
      case 'pf_fdxb',    mpopt = mpoption(mpopt, 'pf.alg', 'FDXB');
      case 'pf_fdbx',    mpopt = mpoption(mpopt, 'pf.alg', 'FDBX');
      case 'pf_gs',      mpopt = mpoption(mpopt, 'pf.alg', 'GS');
      case 'pf_dc',      mpopt = mpoption(mpopt, 'model', 'DC');
      case 'pf_nr_qlim', mpopt = mpoption(mpopt, 'pf.alg', 'NR', 'pf.enforce_q_lims', 1);
      case 'opf_ac',     mpopt = mpoption(mpopt, 'opf.ac.solver', 'MIPS');
      case 'opf_dc',     mpopt = mpoption(mpopt, 'model', 'DC', 'opf.dc.solver', 'MIPS');
    end
    t0 = tic;
    if strncmp(run, 'pf', 2)
      res = runpf(mpc, mpopt);
      f = NaN;
    else
      res = runopf(mpc, mpopt);
      f = res.f;
    end
    et = toc(t0);
    if isfield(res, 'iterations'), its = res.iterations;
    elseif isfield(res, 'raw') && isfield(res.raw, 'output') && isfield(res.raw.output, 'iterations')
      its = res.raw.output.iterations;
    else, its = NaN; end
    fprintf(sum_fd, '%s,%s,%d,%d,%.12g,%.6f\n', name, run, res.success, its, f, et);
    fd = fopen(sprintf('data/matpower81_%s_%s.csv', name, run), 'w');
    fprintf(fd, 'table,row,column,value\n');
    for i = 1:size(res.bus, 1)
      fprintf(fd, 'bus,%d,VM,%.12g\nbus,%d,VA,%.12g\n', i, res.bus(i, VM), i, res.bus(i, VA));
      if strncmp(run, 'opf', 3)
        fprintf(fd, 'bus,%d,LAM_P,%.12g\n', i, res.bus(i, LAM_P));
      end
    end
    for i = 1:size(res.gen, 1)
      fprintf(fd, 'gen,%d,PG,%.12g\ngen,%d,QG,%.12g\n', i, res.gen(i, PG), i, res.gen(i, QG));
    end
    for i = 1:size(res.branch, 1)
      fprintf(fd, 'branch,%d,PF,%.12g\nbranch,%d,QF,%.12g\nbranch,%d,PT,%.12g\nbranch,%d,QT,%.12g\n', ...
        i, res.branch(i, PF), i, res.branch(i, QF), i, res.branch(i, PT), i, res.branch(i, QT));
    end
    fclose(fd);
    printf('%s %s success=%d its=%d f=%g\n', name, run, res.success, its, f);
  end
end
fclose(sum_fd);
