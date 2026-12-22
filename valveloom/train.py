"""Train a small CPU model. Set the same WORK_HOME as the running app."""

import torch
from torch import nn

from localapp import store

from .vision import training


def network():
    return nn.Sequential(
        nn.Conv2d(1, 12, 3, padding=1),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Conv2d(12, 24, 3, padding=1),
        nn.ReLU(),
        nn.MaxPool2d(2),
        nn.Flatten(),
        nn.Linear(24 * 8 * 8, 48),
        nn.ReLU(),
        nn.Linear(48, 5),
    )


def predict(path, x):
    net = network()
    net.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
    with torch.inference_mode():
        return net.eval()(torch.tensor(x[:, None])).softmax(1).numpy()


def train(epochs=9):
    torch.manual_seed(72)
    torch.set_num_threads(2)
    net = network()
    opt = torch.optim.AdamW(net.parameters(), lr=0.003)
    a, b = training(n=240)
    x, y = torch.tensor(a[:, None]), torch.tensor(b, dtype=torch.long)
    for epoch in range(epochs):
        for idx in torch.randperm(len(y)).split(48):
            loss = nn.functional.cross_entropy(net(x[idx]), y[idx])
            opt.zero_grad()
            loss.backward()
            opt.step()
        print(epoch + 1, round(loss.item(), 5))
    path = store("valveloom") / "symbols.pt"
    torch.save(net.state_dict(), path)
    return path


if __name__ == "__main__":
    train()
