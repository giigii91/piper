import torch
torch.manual_seed(0)
x = torch.randn(10000, dtype=torch.float64); d = torch.randn(10000, dtype=torch.float64); a = 1e-6 / d.norm()
y = x.clone(); y.add_(d, alpha=a); y.add_(d, alpha=-2 * a); y.add_(d, alpha=a)
print("coefficients changed by the 2.6.0 restore:", int((y != x).sum()), "of", x.numel(), "max |diff|", float((y - x).abs().max()))
