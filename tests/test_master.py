"""The same network exists three times: PyTorch (training), ONNX (exported) and C++ (inside the search). They must agree."""
import array, sys
from pathlib import Path
import pytest
from helpers import *
from test_properties import play_random
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R / "tools/master"))
BIN = R / "bots/master.bin"
W = list(core.WEIGHTS_HAND)

def positions():
    for n in (2, 3, 4):
        for seed in range(6):
            g, _ = play_random(n, seed, stop=15 + seed * 20)
            if not g.over: yield g.observation(g.current), g.current
def test_cpp_matches_pytorch():
    torch = pytest.importorskip("torch"); import numpy as np
    from model import Net, routes
    torch.manual_seed(1); net = Net(*routes())
    for l in (net.v2, net.pb, net.pl, net.pg): torch.nn.init.normal_(l.weight, 0, .2); torch.nn.init.normal_(l.bias, 0, .2)
    net.eval(); brain = core.Brain(data, net.flat().tolist(), W)
    for o, p in positions():
        node, glob, adj, base = core.features(o, p, W)
        with torch.no_grad(): v, pol = net(*(torch.from_numpy(np.array(x))[None] for x in (node, glob, adj)), torch.tensor([base]))
        cv, cp = brain.run(o, p); assert abs(cv - v.item()) < 2e-3 and np.abs(np.array(cp) - pol[0].numpy()).max() < 2e-3
@pytest.mark.skipif(not BIN.exists(), reason="no trained network yet")
def test_onnx_matches_cpp():
    ort = pytest.importorskip("onnxruntime"); import numpy as np, yaml
    w = yaml.safe_load((R / "bots/master.yaml").read_text())["values"]; s = ort.InferenceSession(str(R / "bots/master.onnx"), providers=["CPUExecutionProvider"])
    brain = core.Brain(data, array.array("f", BIN.read_bytes()).tolist(), w)
    for o, p in positions():
        node, glob, adj, base = core.features(o, p, w); v, pol = s.run(None, dict(node=node[None], glob=glob[None], adj=adj[None], base=np.array([base], np.float32)))
        cv, cp = brain.run(o, p); assert abs(cv - v[0]) < 5e-3 and np.abs(np.array(cp) - pol[0]).max() < 5e-3
def test_features_use_only_the_view():
    for o, p in positions():
        a = core.features(o, p, W)
        for k in range(2): b = core.features(o.sample(k).observation(p), p, W); assert all((x == y).all() if hasattr(x, "all") else x == y for x, y in zip(a, b))
