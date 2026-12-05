import torch, time
torch.manual_seed(0)
def four(v, idx, L):
    return [torch.take_along_dim(v, torch.clamp(idx + o, 0, L - 1), dim=-1) for o in (-1, 0, 1, 2)]
def one(v, idx, L):
    n = idx.shape[-1]
    big = torch.cat([torch.clamp(idx + o, 0, L - 1) for o in (-1, 0, 1, 2)], dim=-1)
    g = torch.take_along_dim(v, big, dim=-1)
    return [g[..., k * n:(k + 1) * n] for k in range(4)]
for shape in ((64, 40, 129), (256, 20, 257)):
    L = shape[-1]
    v0 = torch.randn(shape, dtype=torch.complex128)
    pos = torch.rand(shape, dtype=torch.float64) * (L - 1)
    idx = torch.clamp(torch.floor(pos), 0, L - 2).long()
    w = [torch.randn(shape, dtype=torch.float64) for _ in range(4)]
    res = {}
    for name, f in (("four", four), ("one", one)):
        v = v0.clone().requires_grad_(True)
        out = sum(wk * tk for wk, tk in zip(w, f(v, idx, L)))
        out.abs().sum().backward()
        res[name] = (out.detach(), v.grad.clone())
        t = time.perf_counter()
        for _ in range(30):
            v = v0.clone().requires_grad_(True)
            out = sum(wk * tk for wk, tk in zip(w, f(v, idx, L))); out.abs().sum().backward()
        print(shape, name, f"{(time.perf_counter() - t) / 30 * 1e3:.2f} ms")
    print("forward equal", torch.equal(res["four"][0], res["one"][0]), "grad equal", torch.equal(res["four"][1], res["one"][1]),
          "grad maxdiff", (res["four"][1] - res["one"][1]).abs().max().item())
