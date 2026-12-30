"""Write the trained network to bots/master.onnx (for any ONNX program) and bots/master.bin (for the C++ search).
usage: python tools/master/export.py master_work/net006.pt"""
import array, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT), str(ROOT / "tools"), str(ROOT / "tools/master")]
import torch, yaml
from model import MAXN, NF, NG, Net, routes
st = torch.load(sys.argv[1], map_location="cpu", weights_only=True); net = Net(*routes()); net.load_state_dict(st["net"]); net.eval()
out = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "bots"
ex = (torch.zeros(2, MAXN, NF), torch.zeros(2, NG), torch.zeros(2, 3, MAXN, MAXN), torch.zeros(2))
torch.onnx.export(net, ex, str(out / "master.onnx"), input_names=["node", "glob", "adj", "base"], output_names=["value", "policy"], dynamic_axes={k: {0: "batch"} for k in ("node", "glob", "adj", "base", "value", "policy")}, opset_version=17, dynamo=False)
(out / "master.bin").write_bytes(array.array("f", net.flat().tolist()).tobytes())
w = yaml.safe_load((ROOT / "bots/weights_tuned.yaml").read_text())["values"]
(out / "master.yaml").write_text(yaml.safe_dump(dict(about="Weights used for the network's input features. Must stay as they were during training.", data=st["data"], values=w)))
print("wrote", out / "master.onnx", out / "master.bin")
