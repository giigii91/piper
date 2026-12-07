import sys, time, json
sys.path.insert(0, sys.argv[1])
from phonolab.context import ContextTable
from phonolab.stage_d import EventSet, analyze, write_report
t = time.time()
ev = EventSet.load(sys.argv[2])
table = ContextTable.load(sys.argv[3])
print("loaded", ev.values.shape, time.time() - t, flush=True)
report = analyze(ev, context_table=table, unit_mode=sys.argv[5], bootstrap=int(sys.argv[6]), test_bootstrap=int(sys.argv[7]),
                 top=40, workers=int(sys.argv[8]), progress=lambda name, info: print(name, info, round(time.time() - t), flush=True))
paths = write_report(report, sys.argv[4])
print("done", report["status"], report.get("total_seconds"), sorted(paths), flush=True)
