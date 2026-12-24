"""Optional resume support for local, single-CPU paired fits."""

import torch
from torch.nn import functional as F


def restart(path, model, opt):
    if not path or not path.exists():
        return 0
    state = torch.load(path, weights_only=True, map_location="cpu")
    model.load_state_dict(state["model"])
    opt.load_state_dict(state["optimizer"])
    torch.set_rng_state(state["rng"])
    return state["epoch"]


def snapshot(path, epoch, model, opt):
    if path and (epoch == 1 or epoch % 5 == 0):
        tmp = path.with_suffix(".tmp")
        torch.save(
            dict(
                model=model.state_dict(),
                optimizer=opt.state_dict(),
                rng=torch.get_rng_state(),
                epoch=epoch,
            ),
            tmp,
        )
        tmp.replace(path)
        print(path.name, epoch, flush=True)


def compact_loss(logits, target, weights):
    # All examples contain EOS. The vocabulary head sees only supervised positions.
    valid = target.ne(0)
    ce = F.cross_entropy(logits, target[valid], weight=weights)
    prob = logits.softmax(-1)
    total = prob.new_zeros(len(target), prob.shape[1])
    total.index_add_(0, valid.nonzero()[:, 0], prob)
    return ce, total / valid.sum(1, keepdim=True)
