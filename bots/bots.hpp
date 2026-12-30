// The bots. Each one starts from Engine::observe() output, the same view a person in that seat has.
//   Random   picks any legal move
//   Greedy   tries every action, takes the one its evaluation likes best
//   Planner  beam search over the whole turn with a richer, tuned evaluation
//   Expert   information set Monte Carlo tree search, with the Planner's evaluation as prior and rollout guide
#pragma once
#include <array>
#include <atomic>
#include <chrono>
#include <cmath>
#include <memory>
#include <mutex>
#include <thread>
#include <unordered_map>
#include "../engine/ironwater.hpp"

namespace iw {

// ---------------------------------------------------------------- evaluation: predicted final points for one player
enum W : int { W_CASH, W_CASH2, W_CASH_KNEE, W_INCOME, W_FUTURE, W_LINK_UNEST, W_LINK_GROW, W_READY, W_CONN, W_TEAONLY, W_COLD, W_RAILSALE,
               W_EX0, W_EXUSED, W_EXSHIP, W_STOCK, W_TEA0, W_TEAUSED, W_TEANEED, W_TILE, W_STUCK, W_REACH, W_HOUSES, W_HURRY, W_RIVAL, W_WILD, NW };
inline const char* W_NAMES[NW] = {"cash", "cash_extra", "cash_knee", "income", "future_era", "link_unestablished", "link_growth", "goods_ready", "goods_connected", "goods_tea_only", "goods_cold",
    "goods_sell_in_rail", "mine_base", "mine_used", "mine_can_ship", "stock", "tea_base", "tea_used", "tea_needed", "tiles", "stuck_tier1", "reach", "houses", "hurry", "rival", "wildcard"};
using Weights = std::array<float, NW>;
inline constexpr Weights W_HAND = {.30f, .12f, 25, .24f, .9f, .4f, .15f, .8f, .5f, .4f, .3f, .4f, .4f, .4f, .2f, .15f, .4f, .3f, .15f, .12f, .4f, .06f, .5f, 4, .4f, .5f};
// Greedy uses rounder numbers, ignores rivals and never looks past the action in hand.
inline constexpr Weights W_GREEDY = {.30f, .10f, 25, .24f, .8f, .3f, .1f, .7f, .4f, .2f, .12f, .25f, .25f, .4f, .2f, .1f, .25f, .3f, .1f, .08f, .2f, .04f, .4f, 4, 0, .3f};

enum Term : int { T_POINTS, T_BUILD, T_LINKS, T_INCOME, T_CASH, T_GOODS, T_MINES, T_TEA, T_TILES, T_REACH, T_DEBT, NTERM };
inline const char* T_NAMES[NTERM] = {"points", "buildings", "links", "income", "cash", "goods", "mines", "tea", "tiles", "reach", "debt"};

struct Shared {                                 // facts about a position that do not depend on the player
    int est[MAXN] = {}, open_sites[MAXT] = {}; float unest[MAXN] = {}; uint32_t hc;
};
struct Bot {
    const Data& d; Engine e;
    explicit Bot(const Data& d) : d(d), e(d) {}

    Shared share(const State& s) const {
        Shared h; for (int i = 0; i < d.n_houses; i++) h.est[MAXT + i] = d.house_link;
        for (int i = 0; i < d.n_sites; i++) {
            int t = d.site_town[i]; auto& b = s.b[i];
            if (b.owner < 0) h.open_sites[t] += d.town_open(t, s.n);
            else if (b.est) h.est[t] += d.tile[b.ind][b.tier].link; else h.unest[t] += d.tile[b.ind][b.tier].link;
        }
        h.hc = e.house_comps(s); return h;
    }
    // my actions still to come in this era, and in the whole game
    void clock(const State& s, int p, int& era, int& game, int& pays) const {
        int R = d.rounds[s.n], pos = 0; while (s.order[pos] != p) pos++;
        int now = s.phase == P_OVER ? 0 : pos == s.turn ? s.actions_left : pos > s.turn ? (s.era == RIVER && s.round == 1 ? d.actions_first : d.actions) : 0;
        era = now + (R - s.round) * d.actions; game = era + (s.era == RIVER ? R * d.actions : 0);
        pays = s.era == RIVER ? R - s.round + 1 + R - 1 : R - s.round;
    }
    float eval1(const State& s, const Shared& h, int p, const Weights& w, float* T = nullptr) const {
        const Player& me = s.p[p]; float t[NTERM] = {}; int aE, aG, pays; clock(s, p, aE, aG, pays);
        const int R = d.rounds[s.n]; const bool river = s.era == RIVER; const float fE = std::min(1.f, aE / (2.f * R)), fG = std::min(1.f, aG / (4.f * R));
        const float hurry = std::min(1.f, aE / w[W_HURRY]), alive = std::min(1.f, aG / 5.f);
        t[T_POINTS] = me.points;
        // money
        float knee = w[W_CASH_KNEE], c = me.cash;
        t[T_CASH] = alive * (w[W_CASH] * std::min(c, knee) + w[W_CASH2] * std::min(std::max(0.f, c - knee), 30.f) + .01f * std::max(0.f, c - knee - 30)) + .001f * c;
        const float inc = w[W_INCOME] * std::max(0.f, pays - 1.f + (pays > 0) * .5f);
        t[T_INCOME] = me.income * inc + .002f * me.income;
        if (me.cash + me.income < 0 && pays) t[T_DEBT] = 1.6f * (me.cash + me.income) / (1 + (s.cur() == p) * s.actions_left);
        // tea and stalls that my goods could use, by connected area
        int tea_own[MAXN] = {}, tea_all[MAXN] = {}, slots[MAXN][5] = {}, flasks = me.flasks, wants[MAXN] = {};
        for (int i = 0; i < d.n_sites; i++) { auto& b = s.b[i]; if (b.owner >= 0 && b.ind == TEAHOUSE && b.stock) { int k = s.comp[d.site_town[i]]; tea_all[k] += b.stock; if (b.owner == p) tea_own[k] += b.stock; } }
        for (int i = 0; i < d.n_houses; i++) if (d.house_open(i, s.n)) for (int j = 0; j < 2; j++) if (s.stall_good[i][j] != G_SHUT) slots[s.comp[MAXT + i]][s.stall_good[i][j]] += d.n_pays - s.stall_sold[i][j];
        int goods[MAXS], ng = 0;
        for (int i = 0; i < d.n_sites; i++) {
            auto& b = s.b[i]; if (b.owner != p) continue;
            const TileDef& q = d.tile[b.ind][b.tier]; bool stays = river && !q.river_only; int comp = s.comp[d.site_town[i]];
            if (b.est) { t[T_BUILD] += q.points * (1 + (stays ? w[W_FUTURE] : 0)); continue; }
            if (d.sells[b.ind] >= 0) { goods[ng++] = i; wants[comp] += q.tea; continue; }
            float worth = q.points * (hurry + (stays ? w[W_FUTURE] : 0)) + q.income * inc, used = 1 - (float)b.stock / q.stock;
            if (b.ind == TEAHOUSE) continue;    // after the goods are known
            int res = d.makes[b.ind]; bool ship = h.hc >> comp & 1;
            float P = std::min(1.f, w[W_EX0] * (.4f + .6f * hurry) + w[W_EXUSED] * used + (ship ? w[W_EXSHIP] * std::min(1.f, (d.m_len[res] - s.market[res]) / (float)b.stock) : 0));
            t[T_MINES] += worth * P + w[W_STOCK] * b.stock * alive;
        }
        std::sort(goods, goods + ng, [&](int a, int b) { return d.tile[s.b[a].ind][s.b[a].tier].points > d.tile[s.b[b].ind][s.b[b].tier].points; });
        for (int k = 0; k < ng; k++) {
            auto& b = s.b[goods[k]]; const TileDef& q = d.tile[b.ind][b.tier]; bool stays = river && !q.river_only; int comp = s.comp[d.site_town[goods[k]]], g = d.sells[b.ind];
            bool conn = false, tea = false;
            if (slots[comp][g] > 0) { slots[comp][g]--; conn = true; } else if (slots[comp][G_ANY] > 0) { slots[comp][G_ANY]--; conn = true; }
            if (tea_all[comp] >= q.tea) { tea = true; tea_all[comp] -= q.tea; } else if (tea_all[comp] + flasks >= q.tea) { tea = true; flasks -= q.tea - tea_all[comp]; tea_all[comp] = 0; }
            float P = (conn && tea ? w[W_READY] : conn ? w[W_CONN] : tea ? w[W_TEAONLY] : w[W_COLD]) * hurry;
            t[T_GOODS] += (q.points + q.link) * P + q.income * inc * std::max(P, stays ? w[W_RAILSALE] : 0) + (stays ? q.points * w[W_FUTURE] * (1 - (1 - P) * (1 - w[W_RAILSALE])) : 0);
        }
        for (int i = 0; i < d.n_sites; i++) {
            auto& b = s.b[i]; if (b.owner != p || b.ind != TEAHOUSE || b.est) continue;
            const TileDef& q = d.tile[TEAHOUSE][b.tier]; bool stays = river && !q.river_only; int comp = s.comp[d.site_town[i]];
            float P = std::min(1.f, w[W_TEA0] * (.4f + .6f * hurry) + w[W_TEAUSED] * (1 - (float)b.stock / q.stock) + (wants[comp] >= b.stock ? w[W_TEANEED] : 0));
            t[T_TEA] += (q.points * (1 + (stays ? w[W_FUTURE] : 0)) + q.income * inc + q.link) * P;
        }
        // links and reach
        for (int r = 0; r < d.n_routes; r++) if (s.link[r] == p) {
            int a = d.ra[r], b = d.rb[r];
            t[T_LINKS] += h.est[a] + h.est[b] + w[W_LINK_UNEST] * hurry * (h.unest[a] + h.unest[b]) + w[W_LINK_GROW] * fE * ((a < MAXT ? h.open_sites[a] : 0) + (b < MAXT ? h.open_sites[b] : 0));
        }
        if (aE > 1) {
            int open = 0; uint32_t nc = 0; for (int x = 0; x < MAXN; x++) if (me.net >> x & 1) { nc |= 1u << s.comp[x]; if (x < MAXT) open += h.open_sites[x]; }
            t[T_REACH] += (w[W_REACH] * std::min(open, 10) + w[W_HOUSES] * __builtin_popcount(nc & h.hc)) * std::min(1.f, fE * 2);
        }
        if (me.hand[CARD_WTOWN] + me.hand[CARD_WIND]) t[T_REACH] += w[W_WILD] * hurry;
        // tiles still to build
        for (int k = 0; k < NI; k++) {
            int n1 = me.tiles[k][0], top = n1 ? 0 : me.tiles[k][1] ? 1 : me.tiles[k][2] ? 2 : -1;
            if (top >= 0) t[T_TILES] += w[W_TILE] * d.tile[k][top].points * alive * fG * 2;
            t[T_TILES] -= w[W_STUCK] * n1 * (river ? 1 - fE : 1) * alive;
        }
        float v = 0; for (int i = 0; i < NTERM; i++) v += t[i];
        if (T) std::copy(t, t + NTERM, T);
        return v;
    }
    float eval(const State& s, int p, const Weights& w) const {     // own prospects, less a share of the best rival's
        Shared h = share(s); float v = eval1(s, h, p, w);
        if (w[W_RIVAL] > 0) { float b = -1e9; for (int q = 0; q < s.n; q++) if (q != p) b = std::max(b, eval1(s, h, q, w)); v -= w[W_RIVAL] * b; }
        return v;
    }

    // ---------------------------------------------------------------- whole actions
    struct Move { State s; float v; uint8_t len = 0; Action a[14]; void push(Action x) { if (len < 14) a[len++] = x; } };
    float card_value(const State& s, int p, int c) const {          // how sorry we would be to discard it
        if (c >= CARD_WTOWN) return 5;
        if (c >= CARD_IND) return e.buildable_tier(s, p, c - CARD_IND) >= 0 ? 2.f - (s.p[p].hand[c] > 1) * .4f : .6f;
        int open = 0; for (int k = 0; k < d.site_n[c]; k++) open += s.b[d.site0[c] + k].owner < 0;
        return open ? 1.f + .15f * open - (s.p[p].hand[c] > 1) * .5f + (s.p[p].net >> c & 1 ? .2f : 0) : .1f;
    }
    // Finish an action that has started: pick each source, second link, sale and so on by evaluation.
    void resolve(Move& m, int p, const Weights& w) const {
        static thread_local Actions pool[8]; static thread_local int depth = 0; if (depth >= 7) return;
        Actions& l = pool[depth++];
        while (m.s.phase != P_MAIN && m.s.phase != P_END && m.s.phase != P_OVER) {
            e.legal(m.s, l); int best = 0;
            if (l.n > 1) {
                float bv = -1e9;
                for (int i = 0; i < l.n; i++) {
                    if (l.v[i].t == A_SHIP && i + 1 < l.n && l.v[i + 1].t == A_SHIP && l.v[i + 1].a == l.v[i].a && l.v[i].b > 1) continue;   // ship one or all
                    Move x; x.s = m.s; e.apply(x.s, l.v[i]);
                    float owed = 0;
                    if (m.s.phase != P_SOURCE && x.s.phase == P_SOURCE) {
                        if (w[W_RIVAL] > 0) sources(x.s, p, w);
                        else for (int q = 0; q < 2; q++) owed += w[W_CASH] * e.min_cost(x.s, q, x.s.need[q], x.s.need_comp);   // quick estimate, for rollouts
                    }
                    float v = eval(x.s, p, w) - owed; if (v > bv) { bv = v; best = i; }
                }
            }
            m.push(l.v[best]); e.apply(m.s, l.v[best]);
        }
        depth--;
    }
    void sources(State& s, int p, const Weights& w) const {         // fuel, ore and tea only
        static thread_local Actions l;
        while (s.phase == P_SOURCE) {
            e.legal(s, l); int best = 0; float bv = -1e9;
            if (l.n > 1) for (int i = 0; i < l.n; i++) { State x = s; e.apply(x, l.v[i]); float v = eval(x, p, w); if (v > bv) { bv = v; best = i; } }
            e.apply(s, l.v[best]);
        }
    }
    void moves(const State& s, const Weights& w, std::vector<Move>& out) const {
        out.clear(); const int p = s.cur(); static thread_local Actions l;
        auto go = [&](Action a) { out.emplace_back(); Move& m = out.back(); m.s = s; m.push(a); e.apply(m.s, a); resolve(m, p, w); m.v = eval(m.s, p, w); };
        if (s.phase != P_MAIN) { if (s.phase == P_OVER) return; out.emplace_back(); out.back().s = s; if (s.phase == P_END) { out.back().push({A_END}); e.apply(out.back().s, {A_END}); } else resolve(out.back(), p, w); out.back().v = eval(out.back().s, p, w); return; }
        float cv[NCARD]; int low = -1, low2 = -1;                   // the two cards we would miss least
        for (int c = 0; c < NCARD; c++) if (s.p[p].hand[c]) { cv[c] = card_value(s, p, c); if (low < 0 || cv[c] < cv[low]) low = c; }
        for (int c = 0; c < NCARD; c++) if (s.p[p].hand[c] - (c == low) > 0 && (low2 < 0 || cv[c] < cv[low2])) low2 = c;
        static thread_local std::vector<Action> todo; todo.clear(); e.legal(s, l);
        for (int i = 0; i < l.n; i++) {
            Action a = l.v[i];
            if (a.t == A_BUILD) {                                   // one entry per building: cheapest card, least useful site
                bool skip = false;
                for (auto& x : todo) if (x.t == A_BUILD && x.b == a.b && d.site_town[x.a] == d.site_town[a.a] && (s.b[x.a].owner < 0) == (s.b[a.a].owner < 0)) {
                    auto cost = [&](Action q) { return cv[q.c] + 3 * __builtin_popcount(d.site_mask[q.a]); };
                    if (cost(a) < cost(x)) x = a; skip = true; break;
                }
                if (!skip) todo.push_back(a);
            } else if (a.t == A_SCOUT) { if ((a.c == low && a.a == low2) || (a.c == low2 && a.a == low)) todo.push_back(a); }
            else if (a.c == low) todo.push_back(a);
        }
        auto list = todo; out.reserve(list.size()); for (auto a : list) go(a);
    }

    // ---------------------------------------------------------------- players
    // noise: spread added to each option's value. A noisy bot still prefers sensible moves, so its mistakes look human.
    Move greedy(const State& s, const Weights& w, Rng& r, float noise = 0) const {
        static thread_local std::vector<Move> ms; moves(s, w, ms); int b = 0; float bv = -1e9;
        for (size_t i = 0; i < ms.size(); i++) { float v = ms[i].v + (noise > 0 ? noise * gumbel(r) : 0); if (v > bv) { bv = v; b = i; } }
        return ms[b];
    }
    static float gumbel(Rng& r) { return -std::log(-std::log(r.unit() * .999998 + 1e-6)); }
    // Returns the best plans for the rest of this turn, best first. Each keeps its first action and the value after the last.
    struct Plan { Move first, second; float v; bool two; };
    std::vector<Plan> plans(const State& s, const Weights& w, int beam, Rng& r, float noise = 0) const {
        std::vector<Move> a; moves(s, w, a); for (auto& m : a) if (noise > 0) m.v += noise * gumbel(r);
        std::vector<Plan> out;
        if (s.phase != P_MAIN || s.actions_left < 2) { for (auto& m : a) out.push_back({m, {}, m.v, false}); }
        else {
            std::sort(a.begin(), a.end(), [](auto& x, auto& y) { return x.v > y.v; });
            std::vector<Move> pick; int kinds[16] = {};             // keep some variety: at most half the beam per kind
            for (auto& m : a) if ((int)pick.size() < beam && kinds[m.a[0].t] < std::max(2, beam / 2)) { kinds[m.a[0].t]++; pick.push_back(m); }
            std::vector<Move> b;
            for (auto& m : pick) { if (m.s.phase != P_MAIN) { out.push_back({m, {}, m.v, false}); continue; }
                moves(m.s, w, b); int k = 0; for (size_t i = 0; i < b.size(); i++) { if (noise > 0) b[i].v += noise * gumbel(r); if (b[i].v > b[k].v) k = i; }
                out.push_back({m, b[k], b[k].v, true}); }
        }
        std::sort(out.begin(), out.end(), [](auto& x, auto& y) { return x.v > y.v; });
        return out;
    }

    // ---------------------------------------------------------------- Expert
    struct Cfg { float c = 1.2f, temp = 2.5f, roll_noise = .5f, scale = 45, margin = .5f; int roll_rounds = 1, width = 10, max_nodes = 60000; };
    struct Child { uint32_t key; float prior; int n = 0, node = -1; double w = 0; Move* mv = nullptr; };
    struct Node { std::vector<Child> ch; int n = 0; bool ready = false; std::vector<Move> keep; };
    static uint32_t key(const Move& m) { uint32_t h = 2166136261u; for (int i = 0; i < m.len; i++) { auto a = m.a[i]; if (a.t != A_SCOUT) a.c = 0; h = (h ^ a.code()) * 16777619u; h ^= h >> 13; } return h; }
    struct Result { Move best; int iters = 0; std::vector<std::pair<Move, std::pair<int, float>>> top; };
    struct Leaf {                                                   // learned value and policy, used by Master
        std::function<void(const State&, float*)> value;            // predicted final points for every player
        std::function<void(const State&, int, const std::vector<Move>&, float*)> prior;   // one number per move, added to value / temp
    };

    Result expert(const State& obs, int me, const Weights& w, const Cfg& cfg, int ms, int max_iters, int threads, uint64_t seed, const Leaf* leaf = nullptr) const {
        Result res; std::vector<Move> root; moves(obs, w, root);
        std::sort(root.begin(), root.end(), [](auto& a, auto& b) { return a.v > b.v; });
        if (root.size() == 1) { res.best = root[0]; return res; }
        auto t0 = std::chrono::steady_clock::now();
        std::vector<std::unordered_map<uint32_t, std::pair<int, double>>> tally(threads); std::atomic<int> iters{0};
        auto work = [&](int id) {
            Rng r{seed * 1000003 + id * 7919 + 17}; std::vector<Node> tree(1); std::vector<Move> ms_; tree.reserve(4096);
            struct Step { int node, child, player; }; std::vector<Step> path;
            for (;;) {
                if (max_iters > 0 ? iters.fetch_add(1) >= max_iters : std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count() > ms) break;
                if (max_iters <= 0) iters++;
                State s = e.determinize(obs, me, r.next()); path.clear(); int at = 0; bool own = true;
                while (!s.over()) {
                    int p = s.cur(); if (p != me) own = false;
                    Node& nd = tree[at]; std::vector<int> avail;
                    // My own remaining turn does not depend on hidden cards, so its moves are listed once.
                    if (!(own && nd.ready)) {
                        moves(s, w, ms_); std::sort(ms_.begin(), ms_.end(), [](auto& a, auto& b) { return a.v > b.v; });
                        int lim = std::min<int>(ms_.size(), own ? cfg.width * 2 : cfg.width); float top = ms_[0].v; static thread_local std::vector<float> bias; bias.assign(ms_.size(), 0);
                        if (leaf && leaf->prior && ms_.size() > 1) { ms_.resize(lim); leaf->prior(s, p, ms_, bias.data()); }
                        for (int i = 0; i < lim; i++) {
                            uint32_t k = key(ms_[i]); float pr = std::exp((ms_[i].v - top) / cfg.temp + bias[i]); int f = -1;
                            for (size_t j = 0; j < nd.ch.size(); j++) if (nd.ch[j].key == k) { f = j; break; }
                            if (f < 0) { f = nd.ch.size(); nd.ch.push_back({k, pr}); if (own) nd.keep.push_back(ms_[i]); } else if (!own) nd.ch[f].prior = pr;
                            avail.push_back(f);
                        }
                        nd.ready = true;
                    } else for (size_t j = 0; j < nd.ch.size(); j++) avail.push_back(j);
                    float sum = 0; for (int j : avail) sum += nd.ch[j].prior;
                    int pick = avail[0]; float bu = -1e9; int tot = 0; for (int j : avail) tot += nd.ch[j].n; float sq = std::sqrt((float)tot + 1);
                    float base = nd.n ? 0 : .5f; if (nd.n) { double ws = 0; int c = 0; for (int j : avail) { ws += nd.ch[j].w; c += nd.ch[j].n; } base = c ? ws / c - .05f : .5f; }
                    for (int j : avail) { auto& c = nd.ch[j]; float u = (c.n ? c.w / c.n : base) + cfg.c * c.prior / sum * sq / (1 + c.n) * .3f; if (u > bu) { bu = u; pick = j; } }
                    Child& c = nd.ch[pick]; path.push_back({at, pick, p});
                    // replay the chosen move on this deal
                    const Move* mv = nullptr; if (own) { for (auto& k : nd.keep) if (key(k) == c.key) { mv = &k; break; } } else for (auto& k : ms_) if (key(k) == c.key) { mv = &k; break; }
                    for (int i = 0; i < mv->len; i++) e.apply(s, mv->a[i]);
                    if (s.phase == P_END) { e.apply(s, {A_END}); own = false; }   // cards were drawn
                    bool fresh = c.n == 0;
                    if (fresh || (int)tree.size() >= cfg.max_nodes) break;
                    if (c.node < 0) { int id2 = tree.size(); c.node = id2; tree.emplace_back(); at = id2; } else at = c.node;
                }
                float u[MAXP]; rollout(s, w, cfg, r, u, leaf);
                for (auto& st : path) { auto& nd = tree[st.node]; nd.n++; nd.ch[st.child].n++; nd.ch[st.child].w += u[st.player]; }
            }
            for (auto& c : tree[0].ch) tally[id][c.key] = {c.n, c.w};
        };
        std::vector<std::thread> th; for (int i = 1; i < threads; i++) th.emplace_back(work, i);
        work(0); for (auto& t : th) t.join();
        double best = -1; int total = 0;
        for (auto& m : root) {
            int n = 0; double wv = 0; for (auto& t : tally) { auto it = t.find(key(m)); if (it != t.end()) { n += it->second.first; wv += it->second.second; } }
            if (!n) continue; total += n; res.top.push_back({m, {n, (float)(wv / n)}});
            if (n > best) { best = n; res.best = m; }
        }
        if (best < 0) res.best = root[0];
        std::sort(res.top.begin(), res.top.end(), [](auto& a, auto& b) { return a.second.first > b.second.first; });
        res.iters = total; return res;
    }
    void rollout(State& s, const Weights& w, const Cfg& cfg, Rng& r, float* u, const Leaf* leaf) const {
        // play on quickly until the start of a round, then trust the evaluation
        // (without looking at rivals' prospects, which makes it several times cheaper)
        Weights wr = w; wr[W_RIVAL] = 0; int stop = s.round + (s.era == RAIL ? d.rounds[s.n] : 0) + cfg.roll_rounds;
        while (!s.over() && s.round + (s.era == RAIL ? d.rounds[s.n] : 0) < stop) { Move m = greedy(s, wr, r, cfg.roll_noise); s = m.s; if (s.phase == P_END) e.apply(s, {A_END}); }
        float v[MAXP];
        if (s.over()) for (int i = 0; i < s.n; i++) v[i] = s.p[i].points + .01f * s.p[i].income;
        else if (leaf) leaf->value(s, v);
        else { Shared h = share(s); for (int i = 0; i < s.n; i++) v[i] = eval1(s, h, i, w); }
        for (int i = 0; i < s.n; i++) { float o = -1e9; for (int j = 0; j < s.n; j++) if (j != i) o = std::max(o, v[j]);
            u[i] = 1 / (1 + std::exp(-((1 - cfg.margin) * (v[i] - 90) + cfg.margin * 1.5f * (v[i] - o)) / cfg.scale)); }
    }
};

// ---------------------------------------------------------------- a seat's settings, and games played entirely in C++
enum Kind { K_RANDOM, K_GREEDY, K_PLANNER, K_EXPERT };
struct Seat { int kind = K_GREEDY; Weights w = W_GREEDY; int beam = 10, ms = 0, iters = 200, threads = 1; float noise = 0; Bot::Cfg cfg; std::shared_ptr<Bot::Leaf> leaf; };

inline Bot::Move choose(const Bot& b, const State& obs, int me, const Seat& c, Rng& r) {
    if (c.kind == K_RANDOM) { static thread_local Actions l; b.e.legal(obs, l); uint32_t kinds = 0; for (int i = 0; i < l.n; i++) kinds |= 1u << l.v[i].t;
        int k = r.below(__builtin_popcount(kinds)), t = 0; for (;; t++) if (kinds >> t & 1 && !k--) break;
        int m = 0; Action a; for (int i = 0; i < l.n; i++) if (l.v[i].t == t && !r.below(++m)) a = l.v[i]; Bot::Move mv; mv.s = obs; mv.push(a); return mv; }
    if (obs.phase == P_END) { Bot::Move m; m.s = obs; m.push({A_END}); return m; }
    if (c.kind == K_GREEDY) return b.greedy(obs, c.w, r, c.noise);
    if (c.kind == K_PLANNER) return b.plans(obs, c.w, c.beam, r, c.noise)[0].first;
    return b.expert(obs, me, c.w, c.cfg, c.ms, c.ms > 0 ? 0 : c.iters, c.threads, r.next(), c.leaf.get()).best;
}
struct GameLog { int points[MAXP], seat[MAXP]; uint32_t won = 0; std::vector<float> extra; };
struct Stats { int built[2][NI][NT] = {}, est[2][NI][NT] = {}, acts[2][8] = {}; long link_points = 0, points = 0, notes = 0, players = 0; };

inline GameLog play_game(const Data& d, const std::vector<Seat>& who, uint64_t seed, uint64_t rseed, Stats* st = nullptr) {
    Bot b(d); Engine e(d); int n = who.size(); State s = e.new_game(n, seed); GameLog g{}; Rng r{rseed};
    for (int i = 0; i < n; i++) g.seat[s.order[i]] = i;
    while (!s.over()) {
        int p = s.cur(); State o = e.observe(s, p); Bot::Move m = choose(b, o, p, who[p], r);
        for (int i = 0; i < m.len; i++) {
            if (st && s.phase == P_MAIN) { st->acts[(int)s.era][m.a[i].t]++; if (m.a[i].t == A_BORROW) st->notes += m.a[i].a; if (m.a[i].t == A_BUILD) st->built[(int)s.era][m.a[i].b][e.buildable_tier(s, p, m.a[i].b)]++; }
            State before; if (st && m.a[i].t == A_END) before = s;
            e.apply(s, m.a[i]);
            if (st && m.a[i].t == A_END && (s.over() || s.era != before.era)) {
                for (int q = 0; q < n; q++) { int l, bb; e.era_score(before, q, l, bb); st->link_points += l; }
                for (int i2 = 0; i2 < d.n_sites; i2++) if (before.b[i2].owner >= 0 && before.b[i2].est) st->est[(int)before.era][before.b[i2].ind][before.b[i2].tier]++;
            }
        }
    }
    for (int i = 0; i < n; i++) { g.points[i] = s.p[i].points; if (st) st->points += s.p[i].points; }
    if (st) st->players += n;
    for (int i : e.winners(s)) g.won |= 1u << i;
    return g;
}
}  // namespace iw

// ---------------------------------------------------------------- Python side
namespace iw_py {
namespace py = pybind11; using namespace iw;
std::shared_ptr<Bot::Leaf> brain_leaf(const py::object& b, bool policy);     // in master.hpp
inline Weights weights(const std::vector<float>& v) { if (v.size() != NW) throw std::runtime_error("wrong number of weights"); Weights w; std::copy(v.begin(), v.end(), w.begin()); return w; }
inline Seat seat(const py::dict& c) {
    Seat s; std::string k = c["kind"].cast<std::string>(); s.kind = k == "random" ? K_RANDOM : k == "greedy" ? K_GREEDY : k == "planner" ? K_PLANNER : K_EXPERT;
    s.w = s.kind == K_GREEDY ? W_GREEDY : W_HAND; if (c.contains("weights")) s.w = weights(c["weights"].cast<std::vector<float>>());
#define F(n, T) if (c.contains(#n)) s.n = c[#n].cast<T>();
    F(beam, int) F(ms, int) F(iters, int) F(threads, int) F(noise, float)
#undef F
#define F(n, T) if (c.contains(#n)) s.cfg.n = c[#n].cast<T>();
    F(c, float) F(temp, float) F(roll_noise, float) F(scale, float) F(margin, float) F(roll_rounds, int) F(width, int)
#undef F
    if (c.contains("brain")) s.leaf = brain_leaf(c["brain"], c.contains("policy") ? c["policy"].cast<bool>() : true);
    return s;
}
inline std::vector<uint32_t> codes(const Bot::Move& m) { std::vector<uint32_t> v; for (int i = 0; i < m.len; i++) v.push_back(m.a[i].code()); return v; }
inline py::dict terms(const Bot& b, const State& s, int p, const Weights& w) { float t[NTERM]; Shared h = b.share(s); b.eval1(s, h, p, w, t); py::dict o; for (int i = 0; i < NTERM; i++) o[T_NAMES[i]] = t[i]; return o; }
}

template <class Obs, class Game> void bind_bots(pybind11::module_& m) {
    using namespace iw; using namespace iw_py; namespace py = pybind11;
    std::vector<std::string> names(W_NAMES, W_NAMES + NW); m.attr("WEIGHT_NAMES") = names;
    m.attr("WEIGHTS_HAND") = std::vector<float>(W_HAND.begin(), W_HAND.end()); m.attr("WEIGHTS_GREEDY") = std::vector<float>(W_GREEDY.begin(), W_GREEDY.end());
    // Decide for the player to move. Returns the action codes for one whole action (or for the step in progress).
    m.def("decide", [](const Obs& o, const py::dict& cfg, uint64_t seed) {
        if (o.s.over() || o.s.cur() != o.viewer) throw std::runtime_error("not this player's turn");
        Seat c = seat(cfg); Bot::Move mv; { py::gil_scoped_release g; Bot b(*o.d); Rng r{seed}; mv = choose(b, o.s, o.viewer, c, r); } return codes(mv); });
    // The best few options with their evaluation terms before and after, for hints and explanations.
    m.def("options", [](const Obs& o, std::vector<float> wv, int beam, int limit) {
        Bot b(*o.d); Weights w = weights(wv); Rng r{1}; auto ps = b.plans(o.s, w, beam, r); py::list out; int me = o.viewer;
        for (int i = 0; i < std::min<int>(limit, ps.size()); i++) { auto& p = ps[i]; const State& end = p.two ? p.second.s : p.first.s; py::dict x; x["actions"] = codes(p.first); x["then"] = p.two ? codes(p.second) : std::vector<uint32_t>{}; x["value"] = p.v;
            x["terms"] = terms(b, p.first.s, me, w); x["terms_after_turn"] = terms(b, end, me, w); out.append(x); }
        return out; }, py::arg("obs"), py::arg("weights"), py::arg("beam") = 12, py::arg("limit") = 3);
    m.def("evaluate", [](const Obs& o, int p, std::vector<float> wv) { Bot b(*o.d); return terms(b, o.s, p, weights(wv)); });
    m.def("value", [](const Obs& o, int p, std::vector<float> wv) { Bot b(*o.d); return b.eval(o.s, p, weights(wv)); });
    m.def("expert_search", [](const Obs& o, const py::dict& cfg, uint64_t seed) { Seat c = seat(cfg); Bot b(*o.d); Bot::Result r; { py::gil_scoped_release g; r = b.expert(o.s, o.viewer, c.w, c.cfg, c.ms, c.ms > 0 ? 0 : c.iters, c.threads, seed); }
        py::list t; for (auto& x : r.top) t.append(py::make_tuple(codes(x.first), x.second.first, x.second.second)); return py::make_tuple(codes(r.best), r.iters, t); });
    // Many games in C++. line_up[g] lists which config sits in each player slot of game g. Each game has its own seed.
    m.def("arena", [](std::shared_ptr<Data> d, const std::vector<py::dict>& cfgs, const std::vector<std::vector<int>>& line_up, const std::vector<uint64_t>& seeds, int threads, bool stats) {
        std::vector<Seat> cs; for (auto& c : cfgs) cs.push_back(seat(c)); std::vector<GameLog> out(line_up.size()); Stats total; std::mutex mu;
        { py::gil_scoped_release g; std::atomic<size_t> next{0}; std::vector<std::thread> th;
          auto run = [&] { Stats st; for (size_t i; (i = next++) < line_up.size();) { std::vector<Seat> w; for (int k : line_up[i]) w.push_back(cs[k]); out[i] = play_game(*d, w, seeds[i], seeds[i] * 31 + i * 1000003 + 5, stats ? &st : nullptr); }
              std::lock_guard lk(mu); for (int e = 0; e < 2; e++) { for (int k = 0; k < NI; k++) for (int t = 0; t < NT; t++) { total.built[e][k][t] += st.built[e][k][t]; total.est[e][k][t] += st.est[e][k][t]; } for (int k = 0; k < 8; k++) total.acts[e][k] += st.acts[e][k]; }
              total.link_points += st.link_points; total.points += st.points; total.notes += st.notes; total.players += st.players; };
          for (int i = 1; i < threads; i++) th.emplace_back(run); run(); for (auto& t : th) t.join(); }
        py::list games; for (size_t i = 0; i < out.size(); i++) { int n = line_up[i].size(); games.append(py::make_tuple(std::vector<int>(out[i].points, out[i].points + n), std::vector<int>(out[i].seat, out[i].seat + n), out[i].won)); }
        py::dict st; auto cube = [](int (&a)[2][NI][NT]) { std::vector<std::vector<std::vector<int>>> v(2, std::vector<std::vector<int>>(NI, std::vector<int>(NT))); for (int e = 0; e < 2; e++) for (int k = 0; k < NI; k++) for (int t = 0; t < NT; t++) v[e][k][t] = a[e][k][t]; return v; };
        st["built"] = cube(total.built); st["established"] = cube(total.est); std::vector<std::vector<int>> ac(2, std::vector<int>(7)); for (int e = 0; e < 2; e++) for (int k = 0; k < 7; k++) ac[e][k] = total.acts[e][k]; st["actions"] = ac;
        st["link_points"] = total.link_points; st["points"] = total.points; st["notes"] = total.notes; st["players"] = total.players;
        return py::make_tuple(games, st); }, py::arg("data"), py::arg("configs"), py::arg("line_up"), py::arg("seeds"), py::arg("threads") = 2, py::arg("stats") = false);
}
