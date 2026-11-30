# -*- coding: utf-8 -*-
"""
public_demo_top.py  -  Symmetry demo on a free spinning top
===========================================================
A minimal, self-contained illustration of ONE idea: a model that looks at a
rigid body from the body's own point of view automatically respects the
symmetry of space. Rotate or shift the whole scene, and its prediction rotates
and shifts with it (SE(3) equivariance). A plain network has to learn this
from data and only gets it approximately.

This is a teaching demo. It contains no orbital dynamics, no magnetic field,
no noise handling and none of the benchmark models from the README.

Requires: PyTorch.   Run:  python public_demo_top.py   (about 10-20 s on a CPU)
"""
import torch
import torch.nn as nn

torch.manual_seed(0)
INERTIA = torch.tensor([1.0, 2.0, 3.0])     # asymmetric top
DT = 0.05                                    # one prediction step
TRAIN_STEPS, BATCH = 2000, 512

# State (13 numbers): position r, velocity v, orientation q (unit quaternion w,x,y,z),
# angular velocity w in the body frame.


def qmul(a, b):
    aw, ax, ay, az = a.unbind(-1)
    bw, bx, by, bz = b.unbind(-1)
    return torch.stack([aw * bw - ax * bx - ay * by - az * bz,
                        aw * bx + ax * bw + ay * bz - az * by,
                        aw * by - ax * bz + ay * bw + az * bx,
                        aw * bz + ax * by - ay * bx + az * bw], dim=-1)


def qrot(q, v):
    """Rotate vector v from the body frame into the world frame."""
    qv, w = q[..., 1:], q[..., :1]
    t = 2.0 * torch.cross(qv, v, dim=-1)
    return v + w * t + torch.cross(qv, t, dim=-1)


def qrot_inv(q, v):
    """Rotate vector v from the world frame into the body frame."""
    return qrot(q * q.new_tensor([1.0, -1.0, -1.0, -1.0]), v)


def normalize(q):
    return q / q.norm(dim=-1, keepdim=True)


def deriv(x):
    v, q, w = x[:, 3:6], x[:, 6:10], x[:, 10:13]
    wdot = torch.cross(INERTIA * w, w, dim=-1) / INERTIA              # Euler's equations, no torque
    qdot = 0.5 * qmul(q, torch.cat([torch.zeros_like(w[:, :1]), w], dim=-1))
    return torch.cat([v, torch.zeros_like(v), qdot, wdot], dim=-1)


def true_step(x, substeps=4):
    """Ground truth: one step of a free rigid body (4th-order Runge-Kutta)."""
    h = DT / substeps
    for _ in range(substeps):
        k1 = deriv(x)
        k2 = deriv(x + 0.5 * h * k1)
        k3 = deriv(x + 0.5 * h * k2)
        k4 = deriv(x + h * k3)
        x = x + h / 6.0 * (k1 + 2 * k2 + 2 * k3 + k4)
        x = torch.cat([x[:, :6], normalize(x[:, 6:10]), x[:, 10:]], dim=-1)
    return x


def sample(n):
    return torch.cat([torch.randn(n, 3), 0.5 * torch.randn(n, 3),
                      normalize(torch.randn(n, 4)), 1.5 * torch.randn(n, 3)], dim=-1)


def transform(x, g, t):
    """Rotate the whole scene by quaternion g and shift it by t."""
    return torch.cat([qrot(g, x[:, :3]) + t, qrot(g, x[:, 3:6]), qmul(g, x[:, 6:10]), x[:, 10:]], dim=-1)


class PlainMLP(nn.Module):
    """Sees the 13 raw numbers in world coordinates."""

    def __init__(self, hidden=64):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(13, hidden), nn.SiLU(), nn.Linear(hidden, hidden), nn.SiLU(),
                                 nn.Linear(hidden, 13))

    def forward(self, x):
        y = x + 0.1 * self.net(x)
        return torch.cat([y[:, :6], normalize(y[:, 6:10]), y[:, 10:]], dim=-1)


class BodyFrameMLP(nn.Module):
    """Sees only what the body itself would measure, and answers in body coordinates.
    Position never enters the network, so shifting the scene cannot change the answer;
    all vectors are expressed in the body frame, so rotating the scene cannot either."""

    def __init__(self, hidden=64):
        super().__init__()
        self.net = nn.Sequential(nn.Linear(6, hidden), nn.SiLU(), nn.Linear(hidden, hidden), nn.SiLU(),
                                 nn.Linear(hidden, 12))

    def forward(self, x):
        r, v, q, w = x[:, :3], x[:, 3:6], x[:, 6:10], x[:, 10:13]
        o = 0.1 * self.net(torch.cat([qrot_inv(q, v), w], dim=-1))
        r_new = r + qrot(q, o[:, 0:3])                                  # step, turned back into the world
        v_new = v + qrot(q, o[:, 3:6])
        q_new = normalize(qmul(q, torch.cat([torch.ones_like(o[:, :1]), o[:, 6:9]], dim=-1)))
        return torch.cat([r_new, v_new, q_new, w + o[:, 9:12]], dim=-1)


def error(pred, target):
    """Mean squared error; q and -q describe the same orientation."""
    e = pred - target
    eq = torch.minimum((e[:, 6:10] ** 2).sum(-1), ((pred[:, 6:10] + target[:, 6:10]) ** 2).sum(-1))
    return (e[:, :6] ** 2).sum(-1).mean() + eq.mean() + (e[:, 10:] ** 2).sum(-1).mean()


def train(model):
    opt = torch.optim.Adam(model.parameters(), lr=2e-3)
    for _ in range(TRAIN_STEPS):
        x = sample(BATCH)
        loss = error(model(x), true_step(x))
        opt.zero_grad()
        loss.backward()
        opt.step()
    return model


@torch.no_grad()
def evaluate(model):
    x = sample(4096)
    one_step = error(model(x), true_step(x)).item()
    g, t = normalize(torch.randn(4096, 4)), torch.randn(4096, 3)
    a, b = model(transform(x, g, t)), transform(model(x), g, t)      # "move, then predict" vs "predict, then move"
    dq = torch.minimum((a[:, 6:10] - b[:, 6:10]).abs().amax(-1), (a[:, 6:10] + b[:, 6:10]).abs().amax(-1))
    rest = torch.cat([a[:, :6] - b[:, :6], a[:, 10:] - b[:, 10:]], dim=-1).abs().amax(-1)
    return one_step, torch.maximum(dq, rest).max().item()


if __name__ == "__main__":
    print(f"Training two small networks for {TRAIN_STEPS} steps each ...")
    rows = []
    for name, model in (("Plain MLP (world coordinates)", PlainMLP()), ("Body-frame MLP", BodyFrameMLP())):
        n_params = sum(p.numel() for p in model.parameters())
        rows.append((name, n_params) + evaluate(train(model)))
    print(f"\n{'Model':32s}{'Parameters':>12s}{'One-step error':>18s}{'Symmetry violation':>22s}")
    for name, n_params, one_step, sym in rows:
        print(f"{name:32s}{n_params:>12,d}{one_step:>18.2e}{sym:>22.2e}")
    print("\nSymmetry violation = largest difference between 'move the scene, then predict' and\n"
          "'predict, then move the scene' over 4096 random rotations and shifts. Zero is perfect;\n"
          "values around 1e-6 are floating-point rounding.")
