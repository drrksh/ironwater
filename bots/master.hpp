// Master: Expert's search with the network of net.hpp as its judge, plus the recorder that makes training data.
#pragma once
#include "net.hpp"
namespace iw {
struct Brain { std::shared_ptr<Data> d; Net net; Weights w; };
inline std::shared_ptr<Bot::Leaf> make_leaf(std::shared_ptr<Brain> br, bool policy) {
    auto l = std::make_shared<Bot::Leaf>();
    l->value = [br](const State& s, float* v) { Bot b(*br->d); static thread_local Feat f; for (int p = 0; p < s.n; p++) { features(b, s, p, br->w, f); v[p] = br->net.run(f, nullptr); } };
    if (policy) l->prior = [br](const State& s, int p, const std::vector<Bot::Move>& ms, float* out) { Bot b(*br->d); static thread_local Feat f; float pol[NPOL]; if (ms[0].a[0].t > A_PASS) return; features(b, s, p, br->w, f); br->net.run(f, pol);
        for (size_t i = 0; i < ms.size(); i++) out[i] = std::clamp(pol[policy_index(*br->d, ms[i].a[0])], -4.f, 4.f); };
    return l;
}
constexpr int MAXM = 20;
struct Sample { Feat f; float target; int n_moves; int idx[MAXM]; float offset[MAXM], visits[MAXM]; };
// One self-play game. Value samples are taken for every seat at the start of each round, which is where the search asks for them.
inline void record_game(const Data& d, const std::vector<Seat>& who, uint64_t seed, const Weights& w, std::vector<Sample>& out) {
    Bot b(d); Engine e(d); int n = who.size(); State s = e.new_game(n, seed); Rng r{seed * 77 + 3}; std::vector<int> owner; int last = -1; size_t first = out.size();
    while (!s.over()) {
        int p = s.cur(), clock = s.era * 100 + s.round;
        if (clock != last) { last = clock; for (int q = 0; q < n; q++) { out.emplace_back(); features(b, s, q, w, out.back().f); out.back().n_moves = 0; owner.push_back(q); } }
        State o = e.observe(s, p); const Seat& c = who[p]; Bot::Move m;
        if (c.kind == K_EXPERT && s.phase == P_MAIN) {
            auto res = b.expert(o, p, c.w, c.cfg, 0, c.iters, 1, r.next(), c.leaf.get()); m = res.best;
            if (res.top.size() > 1) { out.emplace_back(); Sample& q = out.back(); features(b, o, p, w, q.f); owner.push_back(p); q.n_moves = std::min<int>(MAXM, res.top.size()); float mx = -1e9, tot = 0; for (auto& t : res.top) mx = std::max(mx, t.first.v);
                for (int i = 0; i < q.n_moves; i++) tot += res.top[i].second.first; for (int i = 0; i < q.n_moves; i++) { q.idx[i] = policy_index(d, res.top[i].first.a[0]); q.offset[i] = (res.top[i].first.v - mx) / c.cfg.temp; q.visits[i] = res.top[i].second.first / tot; }
                if (r.unit() < .15) { double x = r.unit() * tot; for (auto& t : res.top) if ((x -= t.second.first) <= 0) { m = t.first; break; } } }      // some variety
        } else m = choose(b, o, p, c, r);
        for (int i = 0; i < m.len; i++) e.apply(s, m.a[i]);
    }
    for (size_t i = first; i < out.size(); i++) out[i].target = s.p[owner[i - first]].points;
}
}  // namespace iw
inline std::shared_ptr<iw::Bot::Leaf> iw_py::brain_leaf(const pybind11::object& b, bool policy) { return iw::make_leaf(b.cast<std::shared_ptr<iw::Brain>>(), policy); }
template <class Obs, class Game> void bind_master(pybind11::module_& m) {
    using namespace iw; namespace py = pybind11;
    m.attr("NF") = NF; m.attr("NG") = NG; m.attr("HID") = HID; m.attr("HID2") = HID2; m.attr("NPOL") = NPOL; m.attr("MAXR") = MAXR;
    py::class_<Brain, std::shared_ptr<Brain>>(m, "Brain").def(py::init([](std::shared_ptr<Data> d, const std::vector<float>& x, const std::vector<float>& w) { auto b = std::make_shared<Brain>(); b->d = d; b->net.load(x, *d); b->w = iw_py::weights(w); return b; }))
        .def("run", [](const Brain& b, const Obs& o, int p) { Bot bt(*b.d); auto f = std::make_unique<Feat>(); features(bt, o.s, p, b.w, *f); std::vector<float> pol(NPOL); float v = b.net.run(*f, pol.data()); return py::make_tuple(v, pol); });
    m.def("features", [](const Obs& o, int p, const std::vector<float>& w) { Bot b(*o.d); auto f = std::make_unique<Feat>(); features(b, o.s, p, iw_py::weights(w), *f);
        return py::make_tuple(py::array_t<float>({MAXN, NF}, &f->node[0][0]), py::array_t<float>({NG}, f->glob), py::array_t<float>({3, MAXN, MAXN}, &f->adj[0][0][0]), f->base); });
    // Plays games and returns training arrays: nodes, globals, adjacency (as bytes), base value, final points, move count, move index, offset, visits.
    m.def("record", [](std::shared_ptr<Data> d, const std::vector<py::dict>& cfgs, const std::vector<std::vector<int>>& line, uint64_t seed, int threads, const std::vector<float>& wv) {
        std::vector<Seat> cs; for (auto& c : cfgs) cs.push_back(iw_py::seat(c)); Weights w = iw_py::weights(wv); std::vector<std::vector<Sample>> got(threads);
        { py::gil_scoped_release g; std::atomic<size_t> next{0}; std::vector<std::thread> th; auto run = [&](int id) { for (size_t i; (i = next++) < line.size();) { std::vector<Seat> who; for (int k : line[i]) who.push_back(cs[k]); record_game(*d, who, seed + i, w, got[id]); } };
          for (int i = 1; i < threads; i++) th.emplace_back(run, i); run(0); for (auto& t : th) t.join(); }
        py::ssize_t n = 0; for (auto& g : got) n += g.size();
        py::array_t<float> node({n, (py::ssize_t)MAXN, (py::ssize_t)NF}), glob({n, (py::ssize_t)NG}), off({n, (py::ssize_t)MAXM}), vis({n, (py::ssize_t)MAXM}); py::array_t<uint8_t> adj({n, (py::ssize_t)3, (py::ssize_t)MAXN, (py::ssize_t)MAXN});
        py::array_t<float> base(n), tgt(n); py::array_t<int> nm(n), idx({n, (py::ssize_t)MAXM}); py::ssize_t i = 0;
        std::memset(off.mutable_data(), 0, off.nbytes()); std::memset(vis.mutable_data(), 0, vis.nbytes()); std::memset(idx.mutable_data(), 0, idx.nbytes());
        for (auto& g : got) for (auto& q : g) { std::memcpy(node.mutable_data(i), q.f.node, sizeof q.f.node); std::memcpy(glob.mutable_data(i), q.f.glob, sizeof q.f.glob); const float* a = &q.f.adj[0][0][0]; uint8_t* z = adj.mutable_data(i); for (int k = 0; k < 3 * MAXN * MAXN; k++) z[k] = a[k] != 0;
            base.mutable_at(i) = q.f.base; tgt.mutable_at(i) = q.target; nm.mutable_at(i) = q.n_moves; for (int k = 0; k < q.n_moves; k++) { idx.mutable_at(i, k) = q.idx[k]; off.mutable_at(i, k) = q.offset[k]; vis.mutable_at(i, k) = q.visits[k]; } i++; }
        return py::make_tuple(node, glob, adj, base, tgt, nm, idx, off, vis); });
}
