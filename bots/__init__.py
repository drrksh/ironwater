"""Turn an entry from presets.yaml into the settings the engine understands."""
import array
from functools import lru_cache
from pathlib import Path
import yaml
from engine import core, data, DATA_ID
HERE = Path(__file__).resolve().parent

@lru_cache
def presets(): return yaml.safe_load((HERE / "presets.yaml").read_text(encoding="utf-8"))
@lru_cache
def weights(name): return yaml.safe_load((HERE / name).read_text(encoding="utf-8"))["values"]
@lru_cache
def brain(name):
    """The trained network. name is a path without its ending; .bin holds the network, .yaml what it was trained with."""
    p = HERE / name; about = yaml.safe_load(p.with_suffix(".yaml").read_text(encoding="utf-8"))
    if about["data"] != DATA_ID: raise RuntimeError("Master was trained on different game numbers. Train it again with tools/master/train.py.")
    return core.Brain(data, array.array("f", p.with_suffix(".bin").read_bytes()).tolist(), about["values"])
def ready(c): return {**{k: v for k, v in c.items() if k not in ("about", "label")}, **({"weights": weights(c["weights"])} if isinstance(c.get("weights"), str) else {}), **({"brain": brain(c["brain"])} if isinstance(c.get("brain"), str) else {})}
def config(name):
    """Settings for "expert", "expert:ms=100,c=1.5" or a lobby level such as "level-easy"."""
    base, _, extra = name.partition(":"); c = dict(presets()["levels"][base[6:]] if base.startswith("level-") else presets()["bots"][base])
    for kv in filter(None, extra.split(",")): k, v = kv.split("="); c[k] = float(v) if "." in v else int(v) if v.lstrip("-").isdigit() else v
    return ready(c)
