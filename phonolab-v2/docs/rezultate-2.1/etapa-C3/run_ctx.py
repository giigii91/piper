import sys, time, json
sys.path.insert(0, sys.argv[2])
from phonolab.context import load_context, measure_context
from phonolab.measurement import MeasureConfig
c = load_context(sys.argv[1])
t = time.time()
tab = measure_context(c, sys.argv[3], config=MeasureConfig(), splits=("train", "val"), workers=4,
                      progress=lambda done, total: print(f"{done}/{total} {time.time()-t:.0f}s", flush=True))
tab.save(sys.argv[4])
print("done", tab.values.shape, time.time() - t)
