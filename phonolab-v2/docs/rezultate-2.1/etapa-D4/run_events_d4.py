import sys, time
sys.path.insert(0, sys.argv[2])
from phonolab.context import load_context
from phonolab.stage_d import collect_events
c = load_context(sys.argv[1])
t = time.time()
ev = collect_events(c, sys.argv[3], splits=("train",), workers=int(sys.argv[5]), max_sources=int(sys.argv[6]) if len(sys.argv) > 6 else None,
                    progress=lambda done, total: print(f"{done}/{total} {time.time()-t:.0f}s", flush=True))
print("collected", ev.shape, len(ev.values), ev.stats, time.time() - t, flush=True)
ev.save(sys.argv[4])
print("saved", time.time() - t, flush=True)
import resource; print("maxrss_mb", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024)
