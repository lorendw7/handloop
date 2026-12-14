"""Acceptance tests for handloop/lora.py (step 12): LoRALinear, add_lora(), lora_state(), train().
Written first by the assistant; they pass once the four pieces work. Small models on the CPU only:
no download, no GPU."""
import pytest

torch = pytest.importorskip("torch")
from torch import nn  # noqa: E402

from handloop import lora  # noqa: E402


def linear(n_in=6, n_out=4, bias=True, seed=0, dtype=torch.float32):
    torch.manual_seed(seed)
    return nn.Linear(n_in, n_out, bias=bias, dtype=dtype)


class Attention(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.q_proj, self.k_proj, self.v_proj = nn.Linear(d, d), nn.Linear(d, d), nn.Linear(d, d, bias=False)

    def forward(self, x):
        return self.q_proj(x) + self.k_proj(x) + self.v_proj(x)


class Block(nn.Module):
    def __init__(self, d):
        super().__init__()
        self.attn, self.norm, self.mlp = Attention(d), nn.LayerNorm(d), nn.Linear(d, d)

    def forward(self, x):
        return self.mlp(self.norm(self.attn(x)))


class Tiny(nn.Module):
    """Shaped like a transformer where it matters here: blocks in a ModuleList, linear layers with
    the same attribute names in every block, other parameters around them."""

    def __init__(self, d=8, blocks=3):
        super().__init__()
        self.embed = nn.Embedding(20, d)
        self.layers = nn.ModuleList(Block(d) for _ in range(blocks))
        self.head = nn.Linear(d, 2)

    def forward(self, ids):
        x = self.embed(ids)
        for layer in self.layers:
            x = layer(x)
        return self.head(x[:, -1])


def tiny(seed=0):
    torch.manual_seed(seed)
    return Tiny()


IDS = torch.tensor([[1, 2, 3, 4], [5, 6, 7, 8], [9, 10, 11, 12]])


# ---- LoRALinear ----------------------------------------------------------------------------------
def test_shapes_names_and_scale():
    layer = lora.LoRALinear(linear(6, 4), r=2, alpha=8)
    assert isinstance(layer.base, nn.Linear)
    assert isinstance(layer.A, nn.Parameter) and tuple(layer.A.shape) == (2, 6)
    assert isinstance(layer.B, nn.Parameter) and tuple(layer.B.shape) == (4, 2)
    assert layer.scale == pytest.approx(4.0)


def test_b_starts_at_zero_and_a_does_not():
    layer = lora.LoRALinear(linear(), r=3, alpha=3)
    assert torch.count_nonzero(layer.B) == 0
    assert torch.count_nonzero(layer.A) == layer.A.numel()
    assert 0.001 < layer.A.std().item() < 0.1, "A: small random numbers, standard deviation about 0.01"


def test_right_after_wrapping_the_output_is_the_base_layers():
    base = linear()
    x = torch.randn(5, 6)
    before = base(x)
    assert torch.equal(lora.LoRALinear(base, r=2, alpha=4)(x), before)


def test_the_base_layer_is_frozen_and_the_adapter_is_not():
    layer = lora.LoRALinear(linear(), r=2, alpha=4)
    assert not layer.base.weight.requires_grad and not layer.base.bias.requires_grad
    assert layer.A.requires_grad and layer.B.requires_grad
    assert sorted(n for n, p in layer.named_parameters() if p.requires_grad) == ["A", "B"]


def test_a_layer_without_bias_can_be_wrapped():
    layer = lora.LoRALinear(linear(bias=False), r=2, alpha=4)
    assert layer.base.bias is None
    assert layer(torch.randn(3, 6)).shape == (3, 4)


def test_forward_is_the_formula():
    base = linear()
    layer = lora.LoRALinear(base, r=2, alpha=6)
    with torch.no_grad():
        layer.B.copy_(torch.randn(4, 2))
    x = torch.randn(5, 6)
    merged = base.weight + 3.0 * layer.B @ layer.A          # W + (alpha / r) B A
    assert torch.allclose(layer(x), x @ merged.T + base.bias, atol=1e-5)


def test_forward_takes_batch_and_token_dimensions():
    layer = lora.LoRALinear(linear(), r=2, alpha=2)
    with torch.no_grad():
        layer.B.fill_(0.5)
    x = torch.randn(2, 7, 6)
    out = layer(x)
    assert out.shape == (2, 7, 4)
    assert torch.allclose(out[1, 3], layer(x[1, 3]), atol=1e-6)


def test_the_adapter_follows_the_dtype_of_the_base_layer():
    layer = lora.LoRALinear(linear(dtype=torch.float64), r=2, alpha=2)
    assert layer.A.dtype == torch.float64 and layer.B.dtype == torch.float64
    assert layer(torch.randn(3, 6, dtype=torch.float64)).dtype == torch.float64


def test_gradients_reach_the_adapter_only_and_a_waits_for_b():
    layer = lora.LoRALinear(linear(), r=2, alpha=2)
    layer(torch.randn(5, 6)).sum().backward()
    assert layer.base.weight.grad is None and layer.base.bias.grad is None
    assert torch.count_nonzero(layer.B.grad) > 0
    assert torch.count_nonzero(layer.A.grad) == 0      # B is zero, so nothing flows back to A yet


# ---- add_lora ------------------------------------------------------------------------------------
def test_add_lora_wraps_the_named_layers_at_any_depth_and_counts_them():
    model = tiny()
    assert lora.add_lora(model, r=2, alpha=4, targets={"q_proj", "v_proj"}) == 6
    for block in model.layers:
        assert isinstance(block.attn.q_proj, lora.LoRALinear)
        assert isinstance(block.attn.v_proj, lora.LoRALinear)
        assert type(block.attn.k_proj) is nn.Linear and type(block.mlp) is nn.Linear
    assert type(model.head) is nn.Linear


def test_add_lora_keeps_the_layers_own_weights():
    model = tiny()
    old = model.layers[1].attn.q_proj
    lora.add_lora(model, r=2, alpha=4, targets={"q_proj"})
    assert model.layers[1].attn.q_proj.base is old


def test_after_add_lora_only_the_adapters_train():
    model = tiny()
    lora.add_lora(model, r=2, alpha=4, targets={"q_proj", "v_proj"})
    trainable = [n for n, p in model.named_parameters() if p.requires_grad]
    assert len(trainable) == 12 and all(n.endswith((".A", ".B")) for n in trainable)
    assert not model.embed.weight.requires_grad and not model.head.weight.requires_grad
    assert not model.layers[0].norm.weight.requires_grad


def test_add_lora_does_not_change_what_the_model_computes():
    model = tiny()
    before = model(IDS)
    lora.add_lora(model, r=4, alpha=8, targets={"q_proj", "k_proj", "v_proj", "mlp"})
    assert torch.equal(model(IDS), before)


def test_add_lora_with_no_matching_layer_still_freezes_the_model():
    model = tiny()
    assert lora.add_lora(model, r=2, alpha=4, targets={"o_proj"}) == 0
    assert not any(p.requires_grad for p in model.parameters())


def test_a_target_name_that_is_not_a_linear_layer_is_left_alone():
    model = tiny()
    assert lora.add_lora(model, r=2, alpha=4, targets={"norm", "embed", "attn"}) == 0
    assert type(model.layers[0].norm) is nn.LayerNorm and type(model.embed) is nn.Embedding


# ---- lora_state ----------------------------------------------------------------------------------
def test_lora_state_has_the_adapters_and_nothing_else():
    model = tiny()
    lora.add_lora(model, r=2, alpha=4, targets={"q_proj", "v_proj"})
    state = lora.lora_state(model)
    assert len(state) == 12
    assert "layers.0.attn.q_proj.A" in state and "layers.2.attn.v_proj.B" in state
    assert not any("base" in key or key.startswith(("embed", "head")) for key in state)
    assert sum(v.numel() for v in state.values()) < sum(p.numel() for p in model.parameters()) / 2


def test_lora_state_of_a_single_layer():
    assert sorted(lora.lora_state(lora.LoRALinear(linear(), r=2, alpha=2))) == ["A", "B"]


def test_a_saved_adapter_brings_the_behaviour_back():
    trained = tiny()
    lora.add_lora(trained, r=2, alpha=4, targets={"q_proj", "v_proj"})
    with torch.no_grad():
        for name, p in trained.named_parameters():
            if name.endswith(".B"):
                p.copy_(torch.randn_like(p))
    state = lora.lora_state(trained)

    fresh = tiny()                                  # the same base model, as if loaded again
    assert not torch.allclose(fresh(IDS), trained(IDS))
    lora.add_lora(fresh, r=2, alpha=4, targets={"q_proj", "v_proj"})
    missing, unexpected = fresh.load_state_dict(state, strict=False)
    assert unexpected == []
    assert torch.allclose(fresh(IDS), trained(IDS), atol=1e-6)


# ---- train ---------------------------------------------------------------------------------------
def regression(seed=0):
    """A LoRA layer, a target that the frozen base layer alone cannot reach, and batches."""
    torch.manual_seed(seed)
    layer = lora.LoRALinear(nn.Linear(6, 4), r=2, alpha=2)
    want = torch.randn(4, 6)
    batches = [(x, x @ want.T) for x in torch.randn(8, 16, 6)]
    return layer, batches, (lambda batch: ((layer(batch[0]) - batch[1]) ** 2).mean())


def test_train_returns_one_loss_per_batch_as_floats():
    layer, batches, loss_of = regression()
    losses = lora.train([layer.A, layer.B], loss_of, batches, lr=0.01)
    assert len(losses) == 8 and all(type(x) is float for x in losses)


def test_train_makes_the_loss_go_down():
    layer, batches, loss_of = regression()
    losses = lora.train([layer.A, layer.B], loss_of, batches * 40, lr=0.02)
    assert sum(losses[-8:]) < 0.7 * sum(losses[:8])


def test_train_changes_the_adapter_and_not_the_base_layer():
    layer, batches, loss_of = regression()
    weight, a, b = layer.base.weight.clone(), layer.A.clone(), layer.B.clone()
    lora.train([layer.A, layer.B], loss_of, batches * 3, lr=0.02)
    assert torch.equal(layer.base.weight, weight)
    assert not torch.equal(layer.B, b) and not torch.equal(layer.A, a)


def test_train_uses_the_batches_in_order_once_each():
    layer, batches, loss_of = regression()
    seen = []

    def spy(batch):
        seen.append(batch[0])
        return loss_of(batch)
    lora.train([layer.A, layer.B], spy, batches, lr=0.01)
    assert len(seen) == 8 and all(s is b[0] for s, b in zip(seen, batches))


def test_train_is_adamw_with_cleared_gradients():
    """The same batches through a loop written out here give the same numbers. A loop that forgets
    to clear the gradients, or uses another optimiser, ends somewhere else."""
    layer, batches, loss_of = regression(seed=1)
    got = lora.train([layer.A, layer.B], loss_of, batches * 2, lr=0.01)

    twin, twin_batches, twin_loss = regression(seed=1)
    optimizer = torch.optim.AdamW([twin.A, twin.B], lr=0.01)
    want = []
    for batch in twin_batches * 2:
        loss = twin_loss(batch)
        optimizer.zero_grad()
        loss.backward()
        optimizer.step()
        want.append(loss.item())
    assert got == pytest.approx(want, rel=1e-5)
    assert torch.allclose(layer.B, twin.B, atol=1e-6) and torch.allclose(layer.A, twin.A, atol=1e-6)


def test_train_accepts_a_generator_of_parameters_and_of_batches():
    layer, batches, loss_of = regression()
    losses = lora.train((p for p in layer.parameters() if p.requires_grad), loss_of, iter(batches), lr=0.01)
    assert len(losses) == 8
