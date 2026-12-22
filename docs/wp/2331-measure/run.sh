#!/bin/zsh
# WP-2331's measurement, end to end.  Usage, from the rietx worktree's top level:
#   docs/wp/2331-measure/run.sh <out-dir>
# GSAS-II 5.8.4 is maintainer-local (rietx-bench/tools/gsas2); it is run, never read.
M=${0:a:h}
OUT=${1:a}
mkdir -p $OUT/g2
G=~/Code/rietx-bench/tools/gsas2/GSAS-II-5.8.4/pixi/.pixi/envs/default/bin/python
CIF=$PWD/tests/data/nist_srm660c_100a.cif
PY=$PWD/.venv/bin/python
for kv in base:0 X:2 X:10 Y:2 Y:10 Z:2 Z:10 beta-q:0.1 beta-q:0.5 sig-q:1 sig-q:5; do
  k=${kv%%:*}; v=${kv#*:}; tag=${k}_${v}
  sed "s/^${k}:0.0$/${k}:${v}/" $M/base.instprm > $OUT/$tag.instprm
  (cd $OUT/g2 && $G -I $M/g2sim.py $OUT/$tag.instprm $CIF $OUT/$tag.npz ./$tag > $OUT/$tag.log 2>&1)
done
echo "--- base"; $PY $M/compare.py $OUT/base_0.npz $OUT/base_0.instprm
for pair in "X_2 X=gam1*1" "X_10 X=gam1*1" "Y_2 Y=gam2*1" "Y_10 Y=gam2*1" "Z_2 Z=gam0*1" "Z_10 Z=gam0*1"; do
  n=${pair%% *}; echo "--- $pair"; $PY $M/compare.py $OUT/$n.npz $OUT/$n.instprm "${pair#* }"
done
$PY $M/laws.py $OUT/base_0.npz $OUT/beta-q_0.1.npz 0.1 13
$PY $M/laws.py $OUT/base_0.npz $OUT/beta-q_0.5.npz 0.5 13
$PY $M/laws.py $OUT/base_0.npz $OUT/sig-q_1.npz 1 6
$PY $M/laws.py $OUT/base_0.npz $OUT/sig-q_5.npz 5 6
echo "--- probes"
for n in X_10 Y_10; do
  $PY $M/probe_lorentz_sign.py $OUT/$n.npz
  $PY $M/probe_blend_widths.py $OUT/$n.npz
  $PY $M/probe_free_eta.py $OUT/$n.npz
done
$PY $M/probe_exact_convolution.py
