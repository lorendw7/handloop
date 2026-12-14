"""LoRA by hand: a low-rank adapter around a linear layer, and the training loop.

YOU WRITE THIS FILE BY HAND (see docs/guide.zh.md, step 12). The assistant does not write code here.

Fine-tuning changes a model's weights so that it does one task better. Changing all of them is
costly: a 0.5B-parameter model has 0.5B numbers to store per task. LoRA (low-rank adaptation)
leaves every original weight as it is and trains a small addition next to some linear layers:

    y = x W^T + b                     the original layer, W is (out, in), frozen
    y = x W^T + b + (x A^T B^T) * s   with LoRA: A is (r, in), B is (out, r), s = alpha / r

B A is an (out, in) matrix of rank at most r, so it can only express a "simple" change of W, and
it has r * (in + out) numbers instead of in * out. With in = out = 896 and r = 8 that is 14,336
instead of 802,816.

This file is used by eval/detect.py (written by the assistant) to fine-tune a small model into a
detector of injected instructions. Nothing here knows about that task: the four pieces work on any
torch model. Only torch is imported; the peft library is not used.
"""
from typing import Callable, Iterable

import torch
from torch import nn


class LoRALinear(nn.Module):
    """A frozen nn.Linear plus a trainable low-rank addition.

    Attributes (the names matter: eval/detect.py and the tests use them):
        base    the wrapped nn.Linear. Its weight, and its bias when it has one, get
                requires_grad = False.
        A       nn.Parameter of shape (r, base.in_features), filled with small random numbers
                (normal, standard deviation 0.01). Not zeros.
        B       nn.Parameter of shape (base.out_features, r), all zeros.
        scale   the float alpha / r.

    A and B have the dtype and the device of base.weight.

    forward(x) returns base(x) + (x @ A.T @ B.T) * scale. x has any number of leading dimensions
    (a model passes [batch, tokens, in_features]); the last one is in_features.

    Why B starts at zero: B A is then zero, so right after wrapping the model computes exactly what
    it did before, and training starts from the pretrained behaviour. Why A must not also be zero:
    the gradient of B is built from A x, and the gradient of A from B. With both zero, neither
    ever moves.
    """

    def __init__(self, base: nn.Linear, *, r: int, alpha: float):
        super().__init__()
        raise NotImplementedError("step 12: write LoRALinear")

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        raise NotImplementedError("step 12: write LoRALinear.forward()")


def add_lora(model: nn.Module, *, r: int, alpha: float, targets: set[str]) -> int:
    """Freeze the model and put a LoRALinear around some of its linear layers. Returns how many.

    - Every parameter of `model` gets requires_grad = False.
    - Every nn.Linear in the model, at any depth, whose attribute name is in `targets` is replaced
      by LoRALinear(that layer, r=r, alpha=alpha). The attribute name is the last part of the
      module's path: in "layers.3.attn.q_proj" it is "q_proj". Other layers stay as they are,
      also other nn.Linear layers.
    - After the call the only parameters with requires_grad = True are the A and B of the new
      layers, and the model computes the same output as before (B is zero).

    Replacing means setattr(parent, name, new_layer) on the module that holds the layer. Collect
    the layers to replace first and replace them afterwards: changing a model while
    named_modules() is still walking it gives wrong results.
    """
    raise NotImplementedError("step 12: write add_lora()")


def lora_state(model: nn.Module) -> dict[str, torch.Tensor]:
    """The adapter alone: the entries of model.state_dict() whose key ends in ".A" or ".B", or is
    "A" or "B" (a LoRALinear that is the whole model).

    This is what is saved after training, a few megabytes instead of the whole model. To use it:
    load the original model, call add_lora() with the same r and targets, then
    model.load_state_dict(state, strict=False).
    """
    raise NotImplementedError("step 12: write lora_state()")


def train(params: Iterable[nn.Parameter], loss_of: Callable[[object], torch.Tensor],
          batches: Iterable[object], *, lr: float) -> list[float]:
    """One pass over `batches` with the AdamW optimiser. Returns the loss of every step.

    :param params: the parameters to train (for LoRA: the ones with requires_grad = True).
    :param loss_of: loss_of(batch) runs the model on one batch and returns the loss, a tensor
        with one number that has a gradient. What a batch is, is the caller's business.
    :param batches: the batches, in the order to use them. Several epochs are the caller's
        business too: it passes the batches of all epochs.

    Make torch.optim.AdamW(params, lr=lr) with its other settings left at their defaults. Then for
    every batch, in order:
        1. loss = loss_of(batch)
        2. clear the gradients left from the step before (they add up otherwise)
        3. loss.backward()
        4. optimizer.step()
        5. remember loss.item()
    Return the remembered numbers as a list of floats, one per batch.
    """
    raise NotImplementedError("step 12: write train()")
