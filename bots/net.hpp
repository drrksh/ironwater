// Master's network: a small graph neural network over the map, written out by hand so that it can run
// thousands of times a second inside the search. tools/master/model.py holds the same network in PyTorch,
// and tests/test_master.py checks that PyTorch, ONNX and this file agree.
#pragma once
#include "bots.hpp"

namespace iw {
constexpr int NF = 54, NG = 78, HID = 32, HID2 = 64, NPOL = MAXT * NI + MAXR + 10;
struct Feat { float node[MAXN][NF]; float glob[NG]; float adj[3][MAXN][MAXN]; float base; };

inline void features(const Bot& b, const State& s, int p, const Weights& w, Feat& f) {
    const Data& d = b.d; std::memset(&f, 0, sizeof f); Shared h = b.share(s); const int R = d.rounds[s.n];
    for (int x = 0; x < MAXN; x++) {
        if (x < MAXT ? x >= d.n_towns : x - MAXT >= d.n_houses) continue; if (!d.node_open(x, s.n)) continue;
        float* v = f.node[x]; v[0] = 1; v[x < MAXT ? 1 : 2] = 1; v[3] = h.est[x] / 4.f; v[4] = h.unest[x] / 4; v[5] = s.p[p].net >> x & 1; v[6] = h.hc >> s.comp[x] & 1;
        if (x < MAXT) for (int k = 0; k < d.site_n[x]; k++) {
            int i = d.site0[x] + k; auto& q = s.b[i];
            if (q.owner < 0) { for (int j = 0; j < NI; j++) if (d.site_mask[i] >> j & 1) v[7 + j] = 1; continue; }
            int o = q.owner == p ? 0 : 1; v[13 + o * 12 + q.est * 6 + q.ind] += 1 + .5f * q.tier; if (q.stock) v[37 + o * 3 + d.makes[q.ind]] += q.stock / 4.f;
        } else {
            int k = x - MAXT; for (int j = 0; j < 2; j++) if (s.stall_good[k][j] != G_SHUT) { int left = d.n_pays - s.stall_sold[k][j]; v[43 + s.stall_good[k][j]] += left / 3.f; if (left) v[47] += d.pays[(int)s.stall_sold[k][j]] / 4.f; }
            if (s.bonus[k] >= 0) v[48 + std::min<int>(4, s.bonus[k])] = 1;
        }
    }
    for (int r = 0; r < d.n_routes; r++) if (d.route_open(r, s.n)) {
        int a = d.ra[r], c = d.rb[r], k = s.link[r] >= 0 ? (s.link[r] == p ? 0 : 1) : d.r_eras[r] >> s.era & 1 ? 2 : -1; if (k < 0) continue; float z = k == 2 ? .25f : 1; f.adj[k][a][c] = f.adj[k][c][a] = z;
    }
    float tm[NTERM], tr[NTERM], best = -1e9, t[NTERM]; f.base = b.eval1(s, h, p, w, tm); int rv = -1;
    for (int q = 0; q < s.n; q++) if (q != p) { float v = b.eval1(s, h, q, w, t); if (v > best) { best = v; rv = q; std::copy(t, t + NTERM, tr); } }
    float* g = f.glob; int k = 0;
    for (int q : {p, rv}) { auto& x = s.p[q]; for (float v : {x.cash / 40.f, x.income / 15.f, x.points / 60.f, (float)x.flasks, x.tokens / 12.f, x.spent / 30.f, x.hand_n / 6.f, (float)(x.hand[CARD_WTOWN] + x.hand[CARD_WIND])}) g[k++] = v; }
    for (int i = 0; i < NTERM; i++) g[k++] = tm[i] / 25; for (int i = 0; i < NTERM; i++) g[k++] = tr[i] / 25;
    int pos = 0, posr = 0; for (int i = 0; i < s.n; i++) { if (s.order[i] == p) pos = i; if (s.order[i] == rv) posr = i; }
    for (float v : {(f.base - best) / 25, f.base / 100, (float)s.era, s.round / (float)R, (float)(s.n == 2), (float)(s.n == 3), (float)(s.n == 4), (pos - s.turn) / 3.f, (float)(pos < posr), s.cur() == p ? s.actions_left / 2.f : 0, s.market[0] / 12.f, s.market[1] / 9.f, (float)s.high_water}) g[k++] = v;
    for (int i = 0; i < NI; i++) for (int j = 0; j < NT; j++) g[k++] = s.p[p].tiles[i][j] / 2.f;
    int need[3] = {}; for (int i = 0; i < NI; i++) for (int j = 0; j < NT; j++) need[j] += s.p[rv].tiles[i][j]; for (int j = 0; j < 3; j++) g[k++] = need[j] / 8.f;
    if (k > NG) throw std::runtime_error("feature count");
}
// which policy output belongs to a main action
inline int policy_index(const Data& d, Action a) {
    switch (a.t) { case A_BUILD: return d.site_town[a.a] * NI + a.b; case A_LINK: return MAXT * NI + a.a; case A_UPGRADE: return MAXT * NI + MAXR + a.a; default: return MAXT * NI + MAXR + 6 + std::min(3, a.t - A_SELL); }
}
struct Net {
    // layer sizes must match tools/master/model.py. All matrices are stored output-major.
    std::vector<float> in_w, in_b, msg[2][4], msg_b[2], v1_w, v1_b, v2_w, v2_b, pb_w, pb_b, pl_w, pl_b, pg_w, pg_b; int a1[MAXR], a2[MAXR], nr = 0;
    size_t load(const std::vector<float>& x, const Data& d) {
        size_t i = 0; auto take = [&](std::vector<float>& v, int n) { if (i + n > x.size()) throw std::runtime_error("network file too short"); v.assign(x.begin() + i, x.begin() + i + n); i += n; };
        take(in_w, HID * NF); take(in_b, HID); for (int l = 0; l < 2; l++) { for (auto& m : msg[l]) take(m, HID * HID); take(msg_b[l], HID); }
        take(v1_w, HID2 * (HID + NG)); take(v1_b, HID2); take(v2_w, HID2); take(v2_b, 1);
        take(pb_w, NI * (HID + HID2)); take(pb_b, NI); take(pl_w, HID + HID2); take(pl_b, 1); take(pg_w, 10 * HID2); take(pg_b, 10);
        if (i != x.size()) throw std::runtime_error("network file too long"); nr = d.n_routes; for (int r = 0; r < nr; r++) { a1[r] = d.ra[r]; a2[r] = d.rb[r]; } return i;
    }
    // y += x * W for a batch-1 vector, skipping zeros (inputs are sparse). W is stored [out][in], so walk it transposed once at load time would be faster; sizes are small enough.
    static void add(const std::vector<float>& W, const float* x, int in, int out, float* y) { for (int o = 0; o < out; o++) { const float* w = &W[(size_t)o * in]; float a = 0; for (int i = 0; i < in; i++) a += w[i] * x[i]; y[o] += a; } }
    // value: predicted final points. policy may be null.
    float run(const Feat& f, float* policy) const {
        alignas(64) float h[MAXN][HID], z[MAXN][HID], m[MAXN][HID]; bool on[MAXN];
        for (int x = 0; x < MAXN; x++) { on[x] = f.node[x][0] > 0; float* y = h[x]; if (!on[x]) { std::fill(y, y + HID, 0.f); continue; } std::copy(in_b.begin(), in_b.end(), y); add(in_w, f.node[x], NF, HID, y); for (int i = 0; i < HID; i++) y[i] = std::max(0.f, y[i]); }
        for (int l = 0; l < 2; l++) {
            for (int x = 0; x < MAXN; x++) if (on[x]) { std::copy(msg_b[l].begin(), msg_b[l].end(), z[x]); add(msg[l][0], h[x], HID, HID, z[x]); }
            for (int k = 0; k < 3; k++) for (int x = 0; x < MAXN; x++) { if (!on[x]) continue; bool any = false; std::fill(m[x], m[x] + HID, 0.f);
                for (int y = 0; y < MAXN; y++) if (float c = f.adj[k][x][y]; c != 0) { any = true; for (int i = 0; i < HID; i++) m[x][i] += c * h[y][i]; }
                if (any) add(msg[l][k + 1], m[x], HID, HID, z[x]); }
            for (int x = 0; x < MAXN; x++) if (on[x]) for (int i = 0; i < HID; i++) h[x][i] = h[x][i] + std::max(0.f, z[x][i]);
        }
        alignas(64) float c[HID + NG] = {}, g[HID2]; for (int x = 0; x < MAXN; x++) for (int i = 0; i < HID; i++) c[i] += h[x][i] * .1f; std::copy(f.glob, f.glob + NG, c + HID);
        std::copy(v1_b.begin(), v1_b.end(), g); add(v1_w, c, HID + NG, HID2, g); for (float& v : g) v = std::max(0.f, v);
        float v = v2_b[0]; for (int i = 0; i < HID2; i++) v += v2_w[i] * g[i];
        if (policy) {
            float e[HID + HID2]; std::copy(g, g + HID2, e + HID);
            for (int t = 0; t < MAXT; t++) { std::copy(h[t], h[t] + HID, e); float* o = policy + t * NI; std::copy(pb_b.begin(), pb_b.end(), o); add(pb_w, e, HID + HID2, NI, o); }
            for (int r = 0; r < MAXR; r++) { float* o = policy + MAXT * NI + r; *o = 0; if (r >= nr) continue; for (int i = 0; i < HID; i++) e[i] = h[a1[r]][i] + h[a2[r]][i]; *o = pl_b[0]; add(pl_w, e, HID + HID2, 1, o); }
            float* o = policy + MAXT * NI + MAXR; std::copy(pg_b.begin(), pg_b.end(), o); add(pg_w, g, HID2, 10, o);
        }
        return f.base + 20 * v;
    }
};
}  // namespace iw
