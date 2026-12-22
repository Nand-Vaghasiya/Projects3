"""Two independent binary heads on illustrative person crops."""

import numpy as np
import torch
from torch import nn

from localapp import store

from .studio import samples


def model():
    return nn.Sequential(
        nn.Conv2d(3, 12, 3, padding=1),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(12, 20, 3, padding=1),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Flatten(),
        nn.Linear(640, 2),
    )


def predict(a):
    net = model()
    net.load_state_dict(
        torch.load(
            store("ppe_chronicle") / "gear.pt", weights_only=True, map_location="cpu"
        )
    )
    with torch.inference_mode():
        return net.eval()(torch.tensor(a)).sigmoid().numpy()


def train():
    torch.manual_seed(33)
    torch.set_num_threads(2)
    x, y = [
        torch.tensor(np.array(v), dtype=torch.float32) for v in zip(*samples(1200, 960))
    ]
    net = model()
    opt = torch.optim.Adam(net.parameters(), lr=0.004)
    for _ in range(10):
        for indices in torch.randperm(len(y)).split(32):
            loss = nn.functional.binary_cross_entropy_with_logits(
                net(x[indices]), y[indices]
            )
            opt.zero_grad()
            loss.backward()
            opt.step()
    torch.save(net.state_dict(), store("ppe_chronicle") / "gear.pt")


if __name__ == "__main__":
    train()
