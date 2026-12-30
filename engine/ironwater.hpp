// Ironwater rules engine. Pure and deterministic: no I/O, no clock, no global state.
// docs/RULES.md is the specification. Every number comes from Data, which the caller fills from data/*.yaml.
#pragma once
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>

namespace iw {

constexpr int MAXP = 4, MAXT = 20, MAXH = 5, MAXN = MAXT + MAXH, MAXR = 52, MAXS = 48, NI = 6, NT = 3, MAXD = 80, MAXB = 8;
constexpr int CARD_IND = MAXT, CARD_WTOWN = MAXT + NI, CARD_WIND = CARD_WTOWN + 1, NCARD = CARD_WIND + 1;
enum Ind { COLLIERY, FORGE, TEAHOUSE, LOOM, KILN, GLASS };
enum Res { FUEL, ORE, TEA, NONE = -1 };
enum Good { G_CLOTH, G_POTTERY, G_GLASS, G_ANY, G_SHUT };
enum Era { RIVER, RAIL };

struct TileDef { int count, cost, fuel, ore, stock, tea, points, income, link, river_only; };
struct Bonus { int cash, points, income, flasks, free_up; };
struct Data {                                   // filled by load(); see tools/gamedata.py for the order
    int n_towns, n_houses, n_routes, n_sites;
    int town_min[MAXT], site0[MAXT], site_n[MAXT], site_town[MAXS], site_mask[MAXS], house_min[MAXH];
    int ra[MAXR], rb[MAXR], r_eras[MAXR], r_long[MAXR], r_low[MAXR];
    int makes[NI], sells[NI];
    TileDef tile[NI][NT];
    int hand_size, wild_max, rounds[MAXP + 1], town_copies[MAXP + 1], ind_copies[MAXP + 1][NI];
    int n_pays, pays[4], tokens[MAXP + 1][5], n_bonus; Bonus bonus[MAXB]; int house_link;
    int start_cash, start_income, income_min, income_max, flasks, actions, actions_first;
    int m_len[2], m_price[2][16], m_start[2], m_empty[2], porterage, restock, tea_fee;
    int link_tokens, river_cost, river_per, river_per_hw, rail_cost[2], rail_fuel, rail_tea, high_water;
    int max_notes, note_cash, note_income, bank_closed, up_max, up_ore, own_max[2], unpaid;

    void load(const std::vector<int>& v) {
        std::memset(this, 0, sizeof *this);
        size_t i = 0;
        auto g = [&]() { if (i >= v.size()) throw std::runtime_error("game data too short"); return v[i++]; };
        auto lim = [](int x, int m) { if (x < 0 || x > m) throw std::runtime_error("game data too large for the engine"); return x; };
        n_towns = lim(g(), MAXT); n_houses = lim(g(), MAXH); n_routes = lim(g(), MAXR);
        n_sites = 0;
        for (int t = 0; t < n_towns; t++) {
            town_min[t] = g(); site0[t] = n_sites; site_n[t] = g(); lim(n_sites + site_n[t], MAXS);
            for (int s = 0; s < site_n[t]; s++) { site_town[n_sites] = t; site_mask[n_sites++] = g(); }
        }
        for (int h = 0; h < n_houses; h++) house_min[h] = g();
        for (int r = 0; r < n_routes; r++) { ra[r] = g(); rb[r] = g(); r_eras[r] = g(); r_long[r] = g(); r_low[r] = g(); }
        for (int k = 0; k < NI; k++) {
            makes[k] = g(); sells[k] = g();
            for (auto& t : tile[k]) for (int* f : {&t.count, &t.cost, &t.fuel, &t.ore, &t.stock, &t.tea, &t.points, &t.income, &t.link, &t.river_only}) *f = g();
        }
        hand_size = g(); wild_max = g();
        for (int n = 2; n <= MAXP; n++) { rounds[n] = g(); town_copies[n] = g(); for (int& c : ind_copies[n]) c = g(); }
        n_pays = lim(g(), 4); for (int k = 0; k < n_pays; k++) pays[k] = g();
        for (int n = 2; n <= MAXP; n++) for (int& c : tokens[n]) c = g();
        n_bonus = lim(g(), MAXB); for (int k = 0; k < n_bonus; k++) for (int* f : {&bonus[k].cash, &bonus[k].points, &bonus[k].income, &bonus[k].flasks, &bonus[k].free_up}) *f = g();
        for (int* f : {&house_link, &start_cash, &start_income, &income_min, &income_max, &flasks, &actions, &actions_first}) *f = g();
        for (int r = 0; r < 2; r++) { m_len[r] = lim(g(), 16); for (int k = 0; k < m_len[r]; k++) m_price[r][k] = g(); m_start[r] = g(); m_empty[r] = g(); }
        for (int* f : {&porterage, &restock, &tea_fee, &link_tokens, &river_cost, &river_per, &river_per_hw, &rail_cost[0], &rail_cost[1], &rail_fuel, &rail_tea,
                       &high_water, &max_notes, &note_cash, &note_income, &bank_closed, &up_max, &up_ore, &own_max[0], &own_max[1], &unpaid}) *f = g();
        if (i != v.size()) throw std::runtime_error("game data too long");
        for (int n = 2; n <= MAXP; n++) lim(deck_total(n), MAXD);
    }
    bool town_open(int t, int n) const { return town_min[t] <= n; }
    bool house_open(int h, int n) const { return house_min[h] <= n; }
    bool node_open(int x, int n) const { return x < MAXT ? town_open(x, n) : house_open(x - MAXT, n); }
    bool route_open(int r, int n) const { return node_open(ra[r], n) && node_open(rb[r], n); }
    int deck_total(int n) const { int c = 0; for (int t = 0; t < n_towns; t++) c += town_open(t, n) * town_copies[n]; for (int k : ind_copies[n]) c += k; return c; }
    int era_cards(int n, int era) const { int e = n * actions * rounds[n]; return era == RIVER ? e - n * (actions - actions_first) : e; }
};

// ---------------------------------------------------------------- actions
enum AType : uint8_t { A_BUILD, A_LINK, A_UPGRADE, A_SELL, A_BORROW, A_SCOUT, A_PASS,   // main actions, c = card discarded
                       A_SOURCE, A_SALE, A_SHIP, A_FREEUP, A_STOP, A_END };              // steps inside an action
constexpr uint8_t NOCARD = 255, SRC_MARKET = 100, SRC_FLASK = 101;
struct Action {                                 // BUILD site,ind  LINK route  UPGRADE ind  BORROW notes  SCOUT second card, 0 town / 1 industry
    uint8_t t = 0, a = 0, b = 0, c = NOCARD;    // SOURCE site|market|flask  SALE site, house*2+stall  SHIP site,units  FREEUP ind
    uint32_t code() const { return t | a << 8 | b << 16 | (uint32_t)c << 24; }
    static Action from(uint32_t x) { return {(uint8_t)x, (uint8_t)(x >> 8), (uint8_t)(x >> 16), (uint8_t)(x >> 24)}; }
    bool operator==(const Action& o) const { return code() == o.code(); }
};
struct Actions { int n = 0; Action v[1024]; void add(Action x) { if (n < 1024) v[n++] = x; else throw std::runtime_error("too many actions"); } };

// ---------------------------------------------------------------- state
struct Rng {                                    // splitmix64, same results on every machine
    uint64_t s = 0;
    uint64_t next() { uint64_t z = (s += 0x9e3779b97f4a7c15ull); z = (z ^ z >> 30) * 0xbf58476d1ce4e5b9ull; z = (z ^ z >> 27) * 0x94d049bb133111ebull; return z ^ z >> 31; }
    int below(int n) { return (int)((unsigned __int128)next() * (unsigned)n >> 64); }
    double unit() { return (next() >> 11) * 0x1.0p-53; }
    template <class T> void shuffle(T* v, int n) { for (int i = n - 1; i > 0; i--) std::swap(v[i], v[below(i + 1)]); }
};
struct Building { int8_t owner, ind, tier, stock, est; };
struct Player {
    int16_t cash, income, points, spent; int8_t flasks, tokens, hand_n; uint8_t tiles[NI][NT], hand[NCARD]; uint32_t net;
};
enum Phase : int8_t { P_MAIN, P_SOURCE, P_MORE_LINK, P_MORE_UP, P_SELL, P_WORKSHOP, P_END, P_OVER };
enum Cont : int8_t { C_NONE, C_BUILD, C_LINK, C_UP, C_SALE };

struct State {
    int8_t n, era, round, turn, actions_left, phase, cont, count, high_water;
    int8_t order[MAXP], market[2], need[3], ctx_a, ctx_b;
    int8_t link[MAXR], comp[MAXN], stall_good[MAXH][2], stall_sold[MAXH][2], bonus[MAXH];
    Building b[MAXS]; Player p[MAXP]; uint32_t need_comp; uint8_t seen[NCARD];
    // hidden part: other players' hand[] and the three fields below
    uint8_t deck[MAXD]; int16_t deck_n; Rng rng;

    int cur() const { return order[turn]; }
    bool over() const { return phase == P_OVER; }
};
static_assert(std::is_trivially_copyable_v<State>);

struct Engine {
    const Data& d;
    explicit Engine(const Data& d) : d(d) {}

    // ---- setup
    State new_game(int n, uint64_t seed) const {
        if (n < 2 || n > MAXP) throw std::runtime_error("2 to 4 players");
        State s; std::memset((void*)&s, 0, sizeof s);
        s.n = n; s.rng.s = seed;
        for (int i = 0; i < n; i++) s.order[i] = i;
        s.rng.shuffle(s.order, n);
        for (auto& b : s.b) b.owner = -1;
        for (int r = 0; r < 2; r++) s.market[r] = d.m_start[r];
        for (int i = 0; i < n; i++) {
            auto& p = s.p[i]; p.cash = d.start_cash; p.income = d.start_income;
            for (int k = 0; k < NI; k++) for (int t = 0; t < NT; t++) p.tiles[k][t] = d.tile[k][t].count;
        }
        start_era(s, RIVER);
        return s;
    }
    void start_era(State& s, int era) const {
        s.era = era; s.round = 1; s.turn = 0; s.phase = P_MAIN; s.actions_left = era == RIVER ? d.actions_first : d.actions;
        s.high_water = d.high_water == 1;
        std::memset(s.link, -1, sizeof s.link); std::memset(s.seen, 0, sizeof s.seen);
        for (int i = 0; i < MAXN; i++) s.comp[i] = i;
        int8_t tok[MAXH * 2]; int nt = 0;
        for (int g = 0; g < 5; g++) for (int c = 0; c < d.tokens[s.n][g]; c++) tok[nt++] = g;
        s.rng.shuffle(tok, nt);
        int8_t bon[MAXB]; for (int i = 0; i < d.n_bonus; i++) bon[i] = i;
        s.rng.shuffle(bon, d.n_bonus);
        for (int h = 0, k = 0; h < MAXH; h++) {
            bool o = h < d.n_houses && d.house_open(h, s.n);
            for (int j = 0; j < 2; j++) { s.stall_good[h][j] = o ? tok[k * 2 + j] : (int8_t)G_SHUT; s.stall_sold[h][j] = 0; }
            s.bonus[h] = o ? bon[k++] : -1;
        }
        int k = 0;
        for (int t = 0; t < d.n_towns; t++) if (d.town_open(t, s.n)) for (int c = 0; c < d.town_copies[s.n]; c++) s.deck[k++] = t;
        for (int i = 0; i < NI; i++) for (int c = 0; c < d.ind_copies[s.n][i]; c++) s.deck[k++] = CARD_IND + i;
        s.rng.shuffle(s.deck, k);
        s.deck_n = d.era_cards(s.n, era);
        for (int i = 0; i < s.n; i++) {
            auto& p = s.p[i]; p.flasks = d.flasks; p.tokens = d.link_tokens; p.spent = 0; p.net = 0; p.hand_n = 0; std::memset(p.hand, 0, sizeof p.hand);
            draw(s, i);
        }
        for (int i = 0; i < d.n_sites; i++) if (s.b[i].owner >= 0) s.p[s.b[i].owner].net |= 1u << d.site_town[i];
    }
    void draw(State& s, int i) const { auto& p = s.p[i]; while (p.hand_n < d.hand_size && s.deck_n) { p.hand[s.deck[--s.deck_n]]++; p.hand_n++; } }

    // ---- looking things up
    int next_tier(const State& s, int p, int ind) const {        // lowest unbuilt tier, or -1
        for (int t = 0; t < NT; t++) if (s.p[p].tiles[ind][t]) return t;
        return -1;
    }
    int buildable_tier(const State& s, int p, int ind) const { int t = next_tier(s, p, ind); return t >= 0 && s.era == RAIL && d.tile[ind][t].river_only ? -1 : t; }
    uint32_t house_comps(const State& s) const { uint32_t m = 0; for (int h = 0; h < d.n_houses; h++) if (d.house_open(h, s.n)) m |= 1u << s.comp[MAXT + h]; return m; }
    uint32_t net_comps(const State& s, int p) const { uint32_t m = 0; for (int i = 0; i < MAXN; i++) if (s.p[p].net >> i & 1) m |= 1u << s.comp[i]; return m; }
    int price(int res, int units) const { return units <= 0 ? d.m_empty[res] : d.m_price[res][d.m_len[res] - units]; }
    int market_cost(int res, int units, int need, int port) const { int c = 0; for (int i = 0; i < need; i++) c += price(res, units - i) + port; return c; }
    int free_units(const State& s, int res, uint32_t comps, int owner = -1) const {
        int c = 0;
        for (int i = 0; i < d.n_sites; i++) { auto& b = s.b[i]; if (b.owner >= 0 && b.stock && d.makes[b.ind] == res && (owner < 0 || b.owner == owner) && comps >> s.comp[d.site_town[i]] & 1) c += b.stock; }
        return c;
    }
    int min_cost(const State& s, int res, int need, uint32_t comps) const {      // cheapest way to get fuel or ore
        if (!need) return 0;
        int left = need - free_units(s, res, comps);
        return left <= 0 ? 0 : market_cost(res, s.market[res], left, comps & house_comps(s) ? 0 : d.porterage);
    }
    int min_tea(const State& s, int p, int need, uint32_t comps) const {         // 9999 if there is not enough tea
        if (!need) return 0;
        int own = free_units(s, TEA, comps, p) + s.p[p].flasks, rival = free_units(s, TEA, comps) - free_units(s, TEA, comps, p);
        int left = std::max(0, need - own);
        return left > rival ? 9999 : left * d.tea_fee;
    }
    static uint32_t cards_for(const State& s, int p) { uint32_t m = 0; for (int c = 0; c < NCARD; c++) if (s.p[p].hand[c]) m |= 1u << c; return m; }

    bool link_ok(const State& s, int p, int r, int nth) const {
        if (s.link[r] >= 0 || !(d.r_eras[r] >> s.era & 1) || !d.route_open(r, s.n) || !s.p[p].tokens) return false;
        uint32_t ends = 1u << d.ra[r] | 1u << d.rb[r];
        if (s.p[p].net && !(s.p[p].net & ends)) return false;
        if (s.era == RIVER) return s.p[p].cash >= d.river_cost;
        if (s.high_water && d.r_low[r]) return false;
        int cost = d.rail_cost[nth]; if (s.p[p].cash < cost) return false;
        uint32_t comps = 1u << s.comp[d.ra[r]] | 1u << s.comp[d.rb[r]];
        cost += min_cost(s, FUEL, d.rail_fuel, comps);
        if (d.r_long[r]) cost += min_tea(s, p, d.rail_tea, comps);
        return s.p[p].cash >= cost;
    }
    bool upgrade_ok(const State& s, int p, int ind) const { return next_tier(s, p, ind) >= 0 && s.p[p].cash >= min_cost(s, ORE, d.up_ore, net_comps(s, p)); }
    void sales(const State& s, int p, Actions* out, bool& any) const {
        uint32_t hc = house_comps(s);
        for (int i = 0; i < d.n_sites; i++) {
            auto& b = s.b[i]; if (b.owner != p || b.est) continue;
            int c = s.comp[d.site_town[i]], g = d.sells[b.ind];
            if (!(hc >> c & 1)) continue;
            if (g >= 0) {
                int tea = min_tea(s, p, d.tile[b.ind][b.tier].tea, 1u << c); if (tea > s.p[p].cash) continue;
                for (int h = 0; h < d.n_houses; h++) if (d.house_open(h, s.n) && s.comp[MAXT + h] == c)
                    for (int j = 0; j < 2; j++) if ((s.stall_good[h][j] == g || s.stall_good[h][j] == G_ANY) && s.stall_sold[h][j] < d.n_pays) {
                        any = true; if (!out) return; out->add({A_SALE, (uint8_t)i, (uint8_t)(h * 2 + j)});
                    }
            } else if (d.makes[b.ind] == FUEL || d.makes[b.ind] == ORE) {
                int room = d.m_len[d.makes[b.ind]] - s.market[d.makes[b.ind]];
                for (int k = 1; k <= std::min<int>(b.stock, room); k++) { any = true; if (!out) return; out->add({A_SHIP, (uint8_t)i, (uint8_t)k}); }
            }
        }
    }

    // ---- every legal action for the player to move
    void legal(const State& s, Actions& out) const {
        out.n = 0; if (s.phase == P_OVER) return;
        const int p = s.cur(); const Player& me = s.p[p];
        switch (s.phase) {
        case P_END: out.add({A_END}); return;
        case P_SOURCE: {
            int res = s.need[FUEL] ? FUEL : s.need[ORE] ? ORE : TEA, left = s.need[res] - 1;
            int rest = 0;                                       // what the later needs will cost at least
            if (res == FUEL) rest += min_cost(s, ORE, s.need[ORE], s.need_comp) + min_tea(s, p, s.need[TEA], s.need_comp);
            for (int i = 0; i < d.n_sites; i++) {
                auto& b = s.b[i];
                if (b.owner < 0 || !b.stock || d.makes[b.ind] != res || !(s.need_comp >> s.comp[d.site_town[i]] & 1)) continue;
                if (res == TEA && b.owner != p) {
                    int own = free_units(s, TEA, s.need_comp, p) + me.flasks;
                    if (d.tea_fee * (1 + std::max(0, left - own)) > me.cash) continue;
                }
                out.add({A_SOURCE, (uint8_t)i});
            }
            if (res == TEA) { if (me.flasks) out.add({A_SOURCE, SRC_FLASK}); }
            else {
                int port = s.need_comp & house_comps(s) ? 0 : d.porterage, fr = free_units(s, res, s.need_comp);
                int c = price(res, s.market[res]) + port + market_cost(res, s.market[res] - 1, std::max(0, left - fr), port);
                if (c + rest <= me.cash) out.add({A_SOURCE, SRC_MARKET});
            }
            return;
        }
        case P_MORE_LINK: for (int r = 0; r < d.n_routes; r++) if (link_ok(s, p, r, 1)) out.add({A_LINK, (uint8_t)r}); out.add({A_STOP}); return;
        case P_MORE_UP: for (int i = 0; i < NI; i++) if (upgrade_ok(s, p, i)) out.add({A_UPGRADE, (uint8_t)i}); out.add({A_STOP}); return;
        case P_SELL: { bool any = false; sales(s, p, &out, any); if (s.count) out.add({A_STOP}); return; }
        case P_WORKSHOP: for (int i = 0; i < NI; i++) if (next_tier(s, p, i) >= 0) out.add({A_FREEUP, (uint8_t)i}); out.add({A_STOP}); return;
        default: break;
        }
        uint8_t hand[NCARD]; int nh = 0; for (int c = 0; c < NCARD; c++) if (me.hand[c]) hand[nh++] = c;
        for (int ind = 0; ind < NI; ind++) {
            int t = buildable_tier(s, p, ind); if (t < 0) continue;
            const TileDef& td = d.tile[ind][t]; if (td.cost > me.cash) continue;
            bool byind = me.hand[CARD_IND + ind], bywi = me.hand[CARD_WIND];
            for (int town = 0; town < d.n_towns; town++) {
                if (!d.town_open(town, s.n)) continue;
                bool net = !me.net || me.net >> town & 1, a = me.hand[town], w = me.hand[CARD_WTOWN], i1 = net && byind, i2 = net && bywi;
                if (!(a || w || i1 || i2)) continue;
                int mine = 0, ok = -1;
                for (int k = 0; k < d.site_n[town]; k++) mine += s.b[d.site0[town] + k].owner == p;
                for (int k = 0; k < d.site_n[town]; k++) {
                    int site = d.site0[town] + k; if (!(d.site_mask[site] >> ind & 1)) continue;
                    auto& b = s.b[site];
                    if (b.owner < 0 ? mine >= d.own_max[s.era] : !(b.owner == p && b.ind == ind && b.tier < t)) continue;
                    if (ok < 0) { uint32_t c = 1u << s.comp[town]; ok = td.cost + min_cost(s, FUEL, td.fuel, c) + min_cost(s, ORE, td.ore, c) <= me.cash; }
                    if (!ok) break;
                    auto put = [&](int card) { out.add({A_BUILD, (uint8_t)site, (uint8_t)ind, (uint8_t)card}); };
                    if (a) put(town);
                    if (i1) put(CARD_IND + ind);
                    if (w) put(CARD_WTOWN);
                    if (i2) put(CARD_WIND);
                }
            }
        }
        auto each = [&](uint8_t t, uint8_t a) { for (int i = 0; i < nh; i++) out.add({t, a, 0, hand[i]}); };
        for (int r = 0; r < d.n_routes; r++) if (link_ok(s, p, r, 0)) each(A_LINK, r);
        for (int i = 0; i < NI; i++) if (upgrade_ok(s, p, i)) each(A_UPGRADE, i);
        bool any = false; sales(s, p, nullptr, any); if (any) each(A_SELL, 0);
        if (!(s.era == RAIL && s.round > d.rounds[s.n] - d.bank_closed))
            for (int k = 1; k <= d.max_notes; k++) if (me.income + k * d.note_income >= d.income_min) each(A_BORROW, k);
        if (me.hand_n >= 2 && me.hand[CARD_WTOWN] + me.hand[CARD_WIND] < d.wild_max)
            for (int i = 0; i < nh; i++) for (int j = i; j < nh; j++) if (i != j || me.hand[hand[i]] > 1)
                for (int w = 0; w < 2; w++) out.add({A_SCOUT, hand[j], (uint8_t)w, hand[i]});
        each(A_PASS, 0);
    }
    bool is_legal(const State& s, Action a) const { static thread_local Actions l; legal(s, l); for (int i = 0; i < l.n; i++) if (l.v[i] == a) return true; return false; }

    // ---- applying an action. The caller must pass a legal one; apply_checked() verifies first.
    void establish(State& s, Building& b) const { b.est = 1; auto& o = s.p[b.owner]; o.income = std::min<int>(d.income_max, o.income + d.tile[b.ind][b.tier].income); }
    static void pay(State& s, int p, int c) { s.p[p].cash -= c; s.p[p].spent += c; }
    void take_card(State& s, int p, int c) const { auto& q = s.p[p]; q.hand[c]--; q.hand_n--; if (c < CARD_WTOWN) s.seen[c]++; }
    void apply(State& s, Action a) const {
        const int p = s.cur(); Player& me = s.p[p];
        switch (a.t) {
        case A_BUILD: {
            take_card(s, p, a.c); const TileDef& t = d.tile[a.b][buildable_tier(s, p, a.b)];
            pay(s, p, t.cost); s.cont = C_BUILD; s.ctx_a = a.a; s.ctx_b = a.b; s.need[FUEL] = t.fuel; s.need[ORE] = t.ore;
            s.need_comp = 1u << s.comp[d.site_town[a.a]]; gather(s); break;
        }
        case A_LINK: {
            if (a.c != NOCARD) { take_card(s, p, a.c); s.count = 0; }
            pay(s, p, s.era == RIVER ? d.river_cost : d.rail_cost[s.count]);
            int x = d.ra[a.a], y = d.rb[a.a], cx = s.comp[x], cy = s.comp[y], lo = std::min(cx, cy);
            s.link[a.a] = p; me.tokens--; me.net |= 1u << x | 1u << y; s.count++;
            for (auto& c : s.comp) if (c == cx || c == cy) c = lo;
            s.cont = C_LINK;
            if (s.era == RAIL) { s.need[FUEL] = d.rail_fuel; s.need[TEA] = d.r_long[a.a] ? d.rail_tea : 0; s.need_comp = 1u << lo; }
            gather(s); break;
        }
        case A_UPGRADE:
            if (a.c != NOCARD) { take_card(s, p, a.c); s.count = 0; }
            s.cont = C_UP; s.ctx_a = a.a; s.need[ORE] = d.up_ore; s.need_comp = net_comps(s, p); s.count++; gather(s); break;
        case A_SELL: take_card(s, p, a.c); s.count = 0; s.phase = P_SELL; break;
        case A_BORROW: take_card(s, p, a.c); me.cash += a.a * d.note_cash; me.income += a.a * d.note_income; finish(s); break;
        case A_SCOUT: take_card(s, p, a.c); take_card(s, p, a.a); me.hand[a.b ? CARD_WIND : CARD_WTOWN]++; me.hand_n++; finish(s); break;
        case A_PASS: take_card(s, p, a.c); finish(s); break;
        case A_SOURCE: {
            int res = s.need[FUEL] ? FUEL : s.need[ORE] ? ORE : TEA; s.need[res]--;
            if (a.a == SRC_FLASK) me.flasks--;
            else if (a.a == SRC_MARKET) { pay(s, p, price(res, s.market[res]) + (s.need_comp & house_comps(s) ? 0 : d.porterage)); if (s.market[res]) s.market[res]--; }
            else {
                auto& b = s.b[a.a];
                if (res == TEA && b.owner != p) { pay(s, p, d.tea_fee); s.p[b.owner].cash += d.tea_fee; }
                if (!--b.stock) establish(s, b);
            }
            gather(s); break;
        }
        case A_SALE: s.cont = C_SALE; s.ctx_a = a.a; s.ctx_b = a.b; { auto& b = s.b[a.a]; s.need[TEA] = d.tile[b.ind][b.tier].tea; s.need_comp = 1u << s.comp[d.site_town[a.a]]; } gather(s); break;
        case A_SHIP: {
            auto& b = s.b[a.a]; int r = d.makes[b.ind];
            for (int k = 0; k < a.b; k++) { s.market[r]++; b.stock--; me.cash += price(r, s.market[r]); }
            if (!b.stock) establish(s, b);
            s.count++; more_sales(s); break;
        }
        case A_FREEUP: me.tiles[a.a][next_tier(s, p, a.a)]--; more_sales(s); break;
        case A_STOP: if (s.phase == P_WORKSHOP) more_sales(s); else finish(s); break;
        case A_END: end_turn(s); break;
        }
    }
    void apply_checked(State& s, Action a) const { if (!is_legal(s, a)) throw std::runtime_error("illegal action"); apply(s, a); }

    void gather(State& s) const {                               // continue once nothing more is needed
        if (s.need[FUEL] || s.need[ORE] || s.need[TEA]) { s.phase = P_SOURCE; return; }
        const int p = s.cur(); Player& me = s.p[p]; int c = s.cont; s.cont = C_NONE;
        if (c == C_BUILD) {
            int t = buildable_tier(s, p, s.ctx_b); me.tiles[s.ctx_b][t]--;
            s.b[s.ctx_a] = {(int8_t)p, s.ctx_b, (int8_t)t, (int8_t)d.tile[s.ctx_b][t].stock, 0}; me.net |= 1u << d.site_town[s.ctx_a]; finish(s);
        } else if (c == C_LINK) {
            int per = s.era == RAIL ? 2 : s.high_water ? d.river_per_hw : d.river_per; bool more = false;
            if (s.count < per) for (int r = 0; r < d.n_routes && !more; r++) more = link_ok(s, p, r, 1);
            if (more) s.phase = P_MORE_LINK; else finish(s);
        } else if (c == C_UP) {
            me.tiles[s.ctx_a][next_tier(s, p, s.ctx_a)]--; bool more = false;
            if (s.count < d.up_max) for (int i = 0; i < NI && !more; i++) more = upgrade_ok(s, p, i);
            if (more) s.phase = P_MORE_UP; else finish(s);
        } else if (c == C_SALE) {
            int h = s.ctx_b >> 1, j = s.ctx_b & 1; me.cash += d.pays[(int)s.stall_sold[h][j]++]; establish(s, s.b[s.ctx_a]); s.count++;
            int bo = s.bonus[h];
            if (bo >= 0) {
                const Bonus& q = d.bonus[bo]; s.bonus[h] = -1; me.cash += q.cash; me.points += q.points; me.flasks += q.flasks;
                me.income = std::min<int>(d.income_max, me.income + q.income);
                if (q.free_up) for (int i = 0; i < NI; i++) if (next_tier(s, p, i) >= 0) { s.phase = P_WORKSHOP; return; }
            }
            more_sales(s);
        }
    }
    void more_sales(State& s) const { bool any = false; sales(s, s.cur(), nullptr, any); if (any) s.phase = P_SELL; else finish(s); }
    void finish(State& s) const { s.count = 0; s.phase = --s.actions_left > 0 ? P_MAIN : P_END; }
    void end_turn(State& s) const {
        draw(s, s.cur());
        if (++s.turn < s.n) { s.phase = P_MAIN; s.actions_left = s.era == RIVER && s.round == 1 ? d.actions_first : d.actions; return; }
        std::stable_sort(s.order, s.order + s.n, [&](int a, int b) { return s.p[a].spent < s.p[b].spent; });
        bool last = s.round == d.rounds[s.n];
        for (int i = 0; i < s.n; i++) {
            auto& p = s.p[i]; p.spent = 0; if (last && s.era == RAIL) continue;
            p.cash += p.income; if (p.cash < 0) { p.points += p.cash * -d.unpaid; p.cash = 0; }
        }
        if (!last) { s.round++; s.turn = 0; s.phase = P_MAIN; s.actions_left = d.actions; s.high_water = s.round == d.high_water; return; }
        for (int i = 0; i < s.n; i++) { int l, b; era_score(s, i, l, b); s.p[i].points += l + b; }
        if (s.era == RAIL) { s.phase = P_OVER; return; }
        for (int i = 0; i < d.n_sites; i++) if (s.b[i].owner >= 0 && d.tile[s.b[i].ind][s.b[i].tier].river_only) s.b[i] = {-1, 0, 0, 0, 0};
        if (d.restock) for (int r = 0; r < 2; r++) s.market[r] = std::max<int>(s.market[r], d.m_start[r]);
        start_era(s, RAIL);
    }
    void link_values(const State& s, int* v) const {
        for (int i = 0; i < MAXN; i++) v[i] = i < MAXT ? 0 : d.house_link;
        for (int i = 0; i < d.n_sites; i++) if (s.b[i].owner >= 0 && s.b[i].est) v[d.site_town[i]] += d.tile[s.b[i].ind][s.b[i].tier].link;
    }
    void era_score(const State& s, int p, int& links, int& builds) const {       // what this era would score right now
        int v[MAXN]; link_values(s, v); links = builds = 0;
        for (int r = 0; r < d.n_routes; r++) if (s.link[r] == p) links += v[d.ra[r]] + v[d.rb[r]];
        for (int i = 0; i < d.n_sites; i++) if (s.b[i].owner == p && s.b[i].est) builds += d.tile[s.b[i].ind][s.b[i].tier].points;
    }
    std::vector<int> winners(const State& s) const {
        auto key = [&](int i) { auto& p = s.p[i]; return std::tuple(p.points, p.income, p.cash); };
        std::vector<int> w; for (int i = 0; i < s.n; i++) { if (!w.empty() && key(i) > key(w[0])) w.clear(); if (w.empty() || key(i) == key(w[0])) w.push_back(i); }
        return w;
    }

    // ---- hidden information
    // What `viewer` may know: everything public, plus their own hand. -1 is a spectator.
    // Wildcards are taken face up, so who holds one stays visible.
    State observe(const State& s, int viewer) const {
        State o = s;
        for (int i = 0; i < s.n; i++) if (i != viewer) std::memset(o.p[i].hand, 0, CARD_WTOWN);
        std::memset(o.deck, 0, sizeof o.deck); o.rng.s = 0;
        return o;
    }
    // Fill an observation with one random deal that fits everything the viewer knows.
    State determinize(const State& obs, int viewer, uint64_t seed) const {
        State s = obs; Rng r{seed}; uint8_t pool[MAXD]; int k = 0;
        auto left = [&](int c, int copies) { for (int j = copies - s.seen[c] - (viewer >= 0 ? s.p[viewer].hand[c] : 0); j > 0; j--) pool[k++] = c; };
        for (int t = 0; t < d.n_towns; t++) if (d.town_open(t, s.n)) left(t, d.town_copies[s.n]);
        for (int i = 0; i < NI; i++) left(CARD_IND + i, d.ind_copies[s.n][i]);
        r.shuffle(pool, k);
        for (int i = 0; i < s.n; i++) if (i != viewer)
            for (int j = s.p[i].hand[CARD_WTOWN] + s.p[i].hand[CARD_WIND]; j < s.p[i].hand_n; j++) s.p[i].hand[pool[--k]]++;
        for (int j = 0; j < s.deck_n; j++) s.deck[j] = pool[--k];
        s.rng.s = r.next();
        return s;
    }

    // ---- self check, used by the property tests. Returns "" when the state is sound.
    std::string check(const State& s) const {
        auto bad = [](const char* m) { return std::string(m); };
        int cards[NCARD]; for (int c = 0; c < NCARD; c++) cards[c] = s.seen[c];
        int tiles[MAXP][NI][NT] = {}, held = 0;
        for (int i = 0; i < s.n; i++) {
            auto& p = s.p[i]; int h = 0;
            if (p.cash < 0) return bad("negative cash");
            if (p.flasks < 0 || p.tokens < 0) return bad("negative flask or token");
            if (p.income < d.income_min || p.income > d.income_max) return bad("income out of range");
            for (int c = 0; c < NCARD; c++) { h += p.hand[c]; cards[c] += p.hand[c]; }
            if (h != p.hand_n || h > d.hand_size) return bad("hand count");
            if (p.hand[CARD_WTOWN] + p.hand[CARD_WIND] > d.wild_max) return bad("too many wildcards");
            held += h; uint32_t net = 0; int used = 0;
            for (int k = 0; k < NI; k++) for (int t = 0; t < NT; t++) { if (p.tiles[k][t] > d.tile[k][t].count) return bad("tile count"); tiles[i][k][t] = p.tiles[k][t]; }
            for (int r = 0; r < d.n_routes; r++) if (s.link[r] == i) { net |= 1u << d.ra[r] | 1u << d.rb[r]; used++; }
            for (int j = 0; j < d.n_sites; j++) if (s.b[j].owner == i) net |= 1u << d.site_town[j];
            if (net != p.net) return bad("network"); if (used + p.tokens != d.link_tokens) return bad("link tokens");
        }
        for (int i = 0; i < s.deck_n; i++) cards[s.deck[i]]++;
        for (int t = 0; t < d.n_towns; t++) if (cards[t] > d.town_open(t, s.n) * d.town_copies[s.n]) return bad("town cards");
        for (int k = 0; k < NI; k++) if (cards[CARD_IND + k] > d.ind_copies[s.n][k]) return bad("industry cards");
        for (int r = 0; r < 2; r++) if (s.market[r] < 0 || s.market[r] > d.m_len[r]) return bad("market");
        for (int j = 0; j < d.n_sites; j++) {
            auto& b = s.b[j]; if (b.owner < 0) continue; auto& t = d.tile[b.ind][b.tier];
            if (b.owner >= s.n || !(d.site_mask[j] >> b.ind & 1) || !d.town_open(d.site_town[j], s.n)) return bad("building in the wrong place");
            if (b.stock < 0 || b.stock > t.stock) return bad("stock"); if (d.makes[b.ind] >= 0 && (b.stock == 0) != (b.est == 1)) return bad("established");
            if (++tiles[b.owner][b.ind][b.tier] > t.count) return bad("more tiles than exist");
            if (s.era == RAIL && t.river_only) return bad("tier 1 building in the Rail era");
            int mine = 0; for (int q = 0; q < d.n_sites; q++) mine += d.site_town[q] == d.site_town[j] && s.b[q].owner == b.owner;
            if (mine > d.own_max[s.era]) return bad("too many own buildings in a town");
        }
        for (int h = 0; h < d.n_houses; h++) for (int j = 0; j < 2; j++) if (s.stall_sold[h][j] > d.n_pays) return bad("stall");
        for (int r = 0; r < d.n_routes; r++) {
            if (s.link[r] >= 0 && (!(d.r_eras[r] >> s.era & 1) || !d.route_open(r, s.n))) return bad("link on a closed route");
            if (s.link[r] >= 0 && s.comp[d.ra[r]] != s.comp[d.rb[r]]) return bad("connection labels");
        }
        // Cards still to come must match the actions still to be taken in this era.
        int todo = 0;
        if (s.phase != P_OVER) {
            todo = (d.rounds[s.n] - s.round) * s.n * d.actions + (s.n - s.turn - 1) * (s.era == RIVER && s.round == 1 ? d.actions_first : d.actions) + s.actions_left;
            if (s.phase != P_MAIN && s.phase != P_END) todo--;            // the card for the action in progress is already gone
        }
        if (held + s.deck_n != todo) return bad("cards do not match the actions left");
        return "";
    }
};
}  // namespace iw
