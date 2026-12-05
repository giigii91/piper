import argparse, json, sys, torch
from phonolab import jointbench
from phonolab.ast import Node, Spec
from phonolab.end_to_end import JointConfig, fit_joint_many
torch.set_num_threads(2)
args = jointbench.arguments(argparse.ArgumentParser()).parse_args(["--output", "/dev/null", "--seed", sys.argv[1]])
data, labels, source = jointbench.build(args)
train = data["train"]
nodes = [Node.from_dict(tree) for tree in jointbench.FORMULAS.values()]
fits = fit_joint_many(nodes, {"x": train["x"]}, train["labels"], train["speakers"], specs={"x": Spec(source.shape(), "complex")},
                      layouts={"x": "time-frequency"}, fft_sizes={"x": args.window}, time_frames={"x": train["frames"]},
                      conditions=train["conditions"], owners=train["owners"], record_ids=train["records"], classes=labels,
                      config=JointConfig(steps=20, max_rows=512, seed=int(sys.argv[1])), errors="collect")
print("classes", len(labels))
for name, fit in zip(jointbench.FORMULAS, fits):
    if isinstance(fit, BaseException):
        print(name, "ERROR", fit); continue
    s = fit.diagnostics["gradient_verification"]
    init = {r["block"]: r for r in fit.diagnostics["gradient_checks"] if r["point"] == "current"}
    b = init.get("classifier_bias", {})
    print(f"{name:28s} passed {s['passed']} strict {s['strict_rows']} subgrad {s['subgradient_rows']} kinks "
          f"{sorted({r['block'] for r in s['nondifferentiable']})} bias: an {b.get('analytic', 0):+.4f} "
          f"fd {b.get('finite_difference', 0):+.4f} [{b.get('left_derivative', float('nan')):+.4f},{b.get('right_derivative', float('nan')):+.4f}]")
    for phase in ("gradient_checks", "gradient_checks_after_training"):
        for r in fit.diagnostics[phase]:
            if not r["passed"]: print("    FAIL", phase, r["point"], r["block"], r.get("coordinate"), r["kind"], "an", r["analytic"], "fd", r["finite_difference"], "L", r.get("left_derivative"), "R", r.get("right_derivative"), "step", r["step"])
    pc = fit.diagnostics["representation"]["pair_changes"]
    print("   ", {k: (v["pairs_worsened"], v["pairs"], v["mean_improved_while_worst_pair_fell"]) for k, v in pc.items() if v})
