"""Master's network in PyTorch. bots/net.hpp runs the same network in C++; tests/test_master.py compares them."""
import torch
from torch import nn
MAXN, MAXT, NI, NF, NG, HID, HID2, MAXR = 25, 20, 6, 54, 78, 32, 64, 52

class Net(nn.Module):
    """Three kinds of neighbour (my links, rivals' links, open routes), two rounds of message passing.
    Value: predicted final points = the Planner's estimate + 20 x output. Policy: one number per kind of move."""
    def __init__(s, ra, rb):
        super().__init__(); s.inp = nn.Linear(NF, HID)
        s.msg = nn.ModuleList(nn.ModuleList(nn.Linear(HID, HID, bias=k == 0) for k in range(4)) for _ in range(2))
        s.v1, s.v2, s.pb, s.pl, s.pg = nn.Linear(HID + NG, HID2), nn.Linear(HID2, 1), nn.Linear(HID + HID2, NI), nn.Linear(HID + HID2, 1), nn.Linear(HID2, 10)
        nn.init.zeros_(s.v2.weight); nn.init.zeros_(s.v2.bias)          # start out agreeing with the Planner
        for l in (s.pb, s.pl, s.pg): nn.init.zeros_(l.weight); nn.init.zeros_(l.bias)
        pad = [0] * (MAXR - len(ra)); s.register_buffer("ra", torch.tensor(list(ra) + pad)); s.register_buffer("rb", torch.tensor(list(rb) + pad)); s.register_buffer("real", torch.tensor([1.] * len(ra) + [0.] * len(pad)))
    def forward(s, node, glob, adj, base):
        on = node[:, :, :1]; h = torch.relu(s.inp(node)) * on
        for layer in s.msg:
            z = layer[0](h)
            for k in range(3): z = z + layer[k + 1](adj[:, k] @ h)
            h = h + torch.relu(z) * on
        g = torch.relu(s.v1(torch.cat([h.sum(1) * .1, glob], 1))); value = base + 20 * s.v2(g)[:, 0]
        gn = g[:, None]; b = s.pb(torch.cat([h[:, :MAXT], gn.expand(-1, MAXT, -1)], 2)).flatten(1)
        e = h[:, s.ra] + h[:, s.rb]; l = s.pl(torch.cat([e, gn.expand(-1, MAXR, -1)], 2))[:, :, 0] * s.real
        return value, torch.cat([b, l, s.pg(g)], 1)
    def flat(s):
        """Weights in the order bots/net.hpp reads them."""
        out = [s.inp.weight, s.inp.bias]
        for layer in s.msg: out += [layer[0].weight, layer[1].weight, layer[2].weight, layer[3].weight, layer[0].bias]
        for l in (s.v1, s.v2, s.pb, s.pl, s.pg): out += [l.weight, l.bias]
        return torch.cat([x.detach().cpu().flatten() for x in out])

def routes():
    import gamedata
    n = gamedata.Names(); r = n.d["map"]["routes"]; return [n.node[x["a"]] for x in r], [n.node[x["b"]] for x in r]
def adjacency(a): a = a.float(); return torch.stack([a[:, 0], a[:, 1], a[:, 2] * .25], 1)
