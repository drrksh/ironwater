// Python bindings. Game is the full state and stays on the server. Obs is what one seat may see;
// every bot function takes an Obs and nothing else.
#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>
#include <chrono>
#include <functional>
#include <thread>
#include "ironwater.hpp"
#if __has_include("../bots/bots.hpp")
#include "../bots/bots.hpp"
#include "../bots/master.hpp"
#define IW_BOTS 1
#endif
namespace py = pybind11;
using namespace iw;

struct Game { std::shared_ptr<Data> d; State s; Engine e() const { return Engine(*d); } };
struct Obs { std::shared_ptr<Data> d; State s; int viewer; };

static py::dict view(const Data& d, const State& s, int viewer) {
    Engine e(d); py::dict o;
    static const char* PH[] = {"main", "source", "more_link", "more_upgrade", "sell", "workshop", "end", "over"};
    o["players"] = (int)s.n; o["era"] = s.era ? "rail" : "river"; o["round"] = (int)s.round; o["rounds"] = d.rounds[s.n];
    o["turn"] = (int)s.turn; o["current"] = s.over() ? -1 : s.cur(); o["actions_left"] = (int)s.actions_left; o["phase"] = PH[(int)s.phase];
    o["high_water"] = (bool)s.high_water; o["high_water_round"] = d.high_water; o["viewer"] = viewer; o["deck"] = (int)s.deck_n; o["count"] = (int)s.count;
    py::list ord, links, build, stalls, bon, pl, seen;
    for (int i = 0; i < s.n; i++) ord.append((int)s.order[i]);
    for (int r = 0; r < d.n_routes; r++) links.append((int)s.link[r]);
    for (int i = 0; i < d.n_sites; i++) { auto& b = s.b[i]; if (b.owner < 0) build.append(py::none()); else build.append(py::dict(py::arg("owner") = (int)b.owner, py::arg("ind") = (int)b.ind, py::arg("tier") = (int)b.tier + 1, py::arg("stock") = (int)b.stock, py::arg("est") = (bool)b.est)); }
    for (int h = 0; h < d.n_houses; h++) { py::list st; for (int j = 0; j < 2; j++) st.append(py::make_tuple((int)s.stall_good[h][j], (int)s.stall_sold[h][j])); stalls.append(st); bon.append((int)s.bonus[h]); }
    for (int c = 0; c < NCARD; c++) seen.append((int)s.seen[c]);
    for (int i = 0; i < s.n; i++) {
        auto& p = s.p[i]; py::dict q; int l, b; e.era_score(s, i, l, b);
        q["cash"] = (int)p.cash; q["income"] = (int)p.income; q["points"] = (int)p.points; q["spent"] = (int)p.spent; q["flasks"] = (int)p.flasks; q["tokens"] = (int)p.tokens;
        q["cards"] = (int)p.hand_n; q["wild"] = (int)(p.hand[CARD_WTOWN] ? 1 : p.hand[CARD_WIND] ? 2 : 0); q["era_links"] = l; q["era_buildings"] = b; q["net"] = p.net;
        py::list t; for (auto& k : p.tiles) t.append(py::make_tuple((int)k[0], (int)k[1], (int)k[2])); q["tiles"] = t;
        if (i == viewer) { py::list h; for (int c = 0; c < NCARD; c++) for (int k = 0; k < p.hand[c]; k++) h.append(c); q["hand"] = h; }
        pl.append(q);
    }
    o["order"] = ord; o["links"] = links; o["buildings"] = build; o["stalls"] = stalls; o["bonuses"] = bon; o["seats"] = pl; o["discards"] = seen;
    py::list mk; for (int r = 0; r < 2; r++) mk.append(py::dict(py::arg("units") = (int)s.market[r], py::arg("price") = e.price(r, s.market[r]))); o["market"] = mk;
    py::list need; for (int x : s.need) need.append(x); o["need"] = need;
    int port = !s.over() && s.phase == P_SOURCE && !(s.need_comp & e.house_comps(s)) ? d.porterage : 0; o["porterage"] = port;
    if (s.over()) o["winners"] = e.winners(s);
    return o;
}

// Plays random games and checks every state. Returns (games, actions, first problem or "").
static py::tuple stress(const Data& d, int n, int games, uint64_t seed, bool checks) {
    Engine e(d); Rng r{seed}; Actions l; long total = 0; std::string err; int g = 0;
    { py::gil_scoped_release nogil;
      for (; g < games && err.empty(); g++) {
        uint64_t gs = r.next(); State s = e.new_game(n, gs); int steps = 0;
        while (!s.over()) {
            e.legal(s, l); if (!l.n) { err = "no legal action"; break; }
            // choose the kind of action first, so that Pass and Borrow do not crowd out rarer moves
            uint32_t kinds = 0; for (int i = 0; i < l.n; i++) kinds |= 1u << l.v[i].t;
            int k = r.below(__builtin_popcount(kinds)), t = 0; for (;; t++) if (kinds >> t & 1 && !k--) break;
            int m = 0; Action a; for (int i = 0; i < l.n; i++) if (l.v[i].t == t && !r.below(++m)) a = l.v[i];
            e.apply(s, a); total++;
            if (checks) err = e.check(s);
            if (++steps > 4000) err = "game does not end";
            if (!err.empty()) { err += " (seed " + std::to_string(gs) + ", step " + std::to_string(steps) + ")"; break; }
        }
      } }
    return py::make_tuple(g, total, err);
}

PYBIND11_MODULE(_ironwater, m) {
    py::class_<Data, std::shared_ptr<Data>>(m, "Data").def(py::init([](const std::vector<int>& v) { auto d = std::make_shared<Data>(); d->load(v); return d; }));
    py::class_<Obs>(m, "Obs").def("view", [](const Obs& o) { return view(*o.d, o.s, o.viewer); }).def_readonly("viewer", &Obs::viewer)
        .def("raw", [](const Obs& o) { return py::bytes((const char*)&o.s, sizeof(State)); })
        .def("legal", [](const Obs& o) { Actions l; Engine(*o.d).legal(o.s, l); std::vector<uint32_t> v; for (int i = 0; i < l.n; i++) v.push_back(l.v[i].code()); return v; })
        .def("sample", [](const Obs& o, uint64_t seed) { return Game{o.d, Engine(*o.d).determinize(o.s, o.viewer, seed)}; }, "a random full game that fits this observation");
    py::class_<Game>(m, "Game")
        .def(py::init([](std::shared_ptr<Data> d, int n, uint64_t seed) { Game g{d, {}}; g.s = g.e().new_game(n, seed); return g; }))
        .def("legal_actions", [](const Game& g) { Actions l; g.e().legal(g.s, l); std::vector<uint32_t> v; for (int i = 0; i < l.n; i++) v.push_back(l.v[i].code()); return v; })
        .def("apply", [](Game& g, uint32_t a) { g.e().apply_checked(g.s, Action::from(a)); })
        .def("observation", [](const Game& g, int v) { return Obs{g.d, g.e().observe(g.s, v), v}; })
        .def("full_view", [](const Game& g) { return view(*g.d, g.s, g.s.over() ? -1 : g.s.cur()); })
        .def("score", [](const Game& g) { std::vector<std::tuple<int, int, int>> r; for (int i = 0; i < g.s.n; i++) { int l, b; g.e().era_score(g.s, i, l, b); r.emplace_back(g.s.p[i].points, l, b); } return r; }, "per player: points so far, and what links and buildings would score now")
        .def("winners", [](const Game& g) { return g.e().winners(g.s); })
        .def("check", [](const Game& g) { return g.e().check(g.s); })
        .def("copy", [](const Game& g) { return g; })
        .def("hand", [](const Game& g, int p) { std::vector<int> h; for (int c = 0; c < NCARD; c++) for (int k = 0; k < g.s.p[p].hand[c]; k++) h.push_back(c); return h; })
        .def("deck_cards", [](const Game& g) { return std::vector<int>(g.s.deck, g.s.deck + g.s.deck_n); })
        .def("raw", [](const Game& g) { return py::bytes((const char*)&g.s, sizeof(State)); })
        .def_property_readonly("over", [](const Game& g) { return g.s.over(); })
        .def_property_readonly("players", [](const Game& g) { return (int)g.s.n; })
        .def_property_readonly("current", [](const Game& g) { return g.s.over() ? -1 : g.s.cur(); })
        .def_property_readonly("phase", [](const Game& g) { return (int)g.s.phase; })
        // Test helpers: set up a position by hand.
        .def("_set_player", [](Game& g, int p, int cash, int income, std::vector<int> hand) { auto& q = g.s.p[p]; q.cash = cash; q.income = income; std::memset(q.hand, 0, NCARD); for (int c : hand) q.hand[c]++; q.hand_n = hand.size(); })
        .def("_set_tiles", [](Game& g, int p, int ind, std::vector<int> t) { for (int i = 0; i < NT; i++) g.s.p[p].tiles[ind][i] = t[i]; })
        .def("_set_building", [](Game& g, int site, int owner, int ind, int tier, int stock, bool est) { g.s.b[site] = {(int8_t)owner, (int8_t)ind, (int8_t)(tier - 1), (int8_t)stock, (int8_t)est}; g.s.p[owner].net |= 1u << g.d->site_town[site]; })
        .def("_set_link", [](Game& g, int r, int owner) { int x = g.d->ra[r], y = g.d->rb[r], cx = g.s.comp[x], cy = g.s.comp[y]; g.s.link[r] = owner; g.s.p[owner].net |= 1u << x | 1u << y; for (auto& c : g.s.comp) if (c == cx || c == cy) c = std::min(cx, cy); })
        .def("_set_demand", [](Game& g, int h, std::vector<int> goods, std::vector<int> sold, int bonus) { for (int j = 0; j < 2; j++) { g.s.stall_good[h][j] = goods[j]; g.s.stall_sold[h][j] = sold[j]; } g.s.bonus[h] = bonus; })
        .def("_set_clock", [](Game& g, int era, int round, int turn, int left, std::vector<int> order) { g.s.era = era; g.s.round = round; g.s.turn = turn; g.s.actions_left = left; g.s.phase = P_MAIN; g.s.high_water = round == g.d->high_water; for (size_t i = 0; i < order.size(); i++) g.s.order[i] = order[i]; })
        .def("_set_market", [](Game& g, int fuel, int ore) { g.s.market[0] = fuel; g.s.market[1] = ore; })
        .def("_set_misc", [](Game& g, int p, int flasks, int tokens, int spent) { g.s.p[p].flasks = flasks; g.s.p[p].tokens = tokens; g.s.p[p].spent = spent; });
    m.def("stress", &stress, py::arg("data"), py::arg("players"), py::arg("games"), py::arg("seed") = 1, py::arg("checks") = true);
    m.attr("STATE_BYTES") = sizeof(State);
#ifdef IW_BOTS
    bind_bots<Obs, Game>(m); bind_master<Obs, Game>(m);
#endif
}
