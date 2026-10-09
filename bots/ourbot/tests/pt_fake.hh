// Port of the v22 tests/conftest.py for the pytest port (spec docs/specs/2026-10-04-port-pytests.md).
// Porting guide: tests/PT_PORTING.md.
//
// - pt::FakeCt: conftest's FakeCt. Holds the board as plain containers the test edits (parts, pearls, kelp,
//   portals, sonar_in, echoes, ...) and converts to unswbc::Controller& where a bot function wants one:
//   each conversion rebuilds the real Controller (7x7 window, head, length, sonar) from the current fields
//   and makes this FakeCt the one that collects what is printed. The C++ helper prints its commands, so the
//   lines printed while a FakeCt is the collector land in ct.sent ("MOVE N", "SPLIT 2", "SONAR N 123") or
//   ct.logs ("LOG a b" -> "a b"), as Python's FakeCt lists them.
// - pt::dir_between, pt::DIRS, pt::OFF: conftest's helpers.
// - pt::reset(): every autouse fixture (enemy table, intel board, pearl veto, pearl claims, portal probe) plus
//   the C++ per-process state that would leak between tests (safety/pathfinding caches, friendly_log,
//   ally_log, checks::log, explorer::reset(), actions::_sent, normal_turn/routes/probable globals, merge_target,
//   symmetry::sym, childtask, every hp:: value, config::DEBUG).
// - PT_TEST(name): TEST(name) with pt::reset() before and after the body; an uncaught exception fails the
//   test instead of aborting the run.
// - pt::HpGuard: saves every hp:: value and config::DEBUG, restores them when it goes out of scope.
// - pt::capture(f): what f prints (Python's capsys).
// - pt::split / pt::startswith / pt::items: Python str.split(), str.startswith, a PyDict as a list of pairs.
// - operator<< for the containers CHECK_EQ prints (vector, optional, pair, tuple, set, map), in Python repr style.
#pragma once
#include "actions.hpp"
#include "check.hh"
#include "checks.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "portalprobe.hpp"
#include "probable.hpp"
#include "pseudoqueen.hpp"
#include "childtask.hpp"
#include "routes.hpp"
#include "safety.hpp"
#include "symmetry.hpp"
#include <array>
#include <cstdint>
#include <cstdio>
#include <exception>
#include <iostream>
#include <map>
#include <optional>
#include <set>
#include <sstream>
#include <stdexcept>
#include <streambuf>
#include <string>
#include <tuple>
#include <type_traits>
#include <utility>
#include <vector>

namespace pt {

using XY = std::pair<int, int>;               // Python (x, y)
using XYD = std::tuple<int, int, int>;        // Python (x, y, d): the edge on side d of tile (x, y)
using D = unswbc::Direction;                  // D::NORTH ... (Python `Direction as D`)
using Team = unswbc::Team;                    // Team::A, Team::B
using Strs = std::vector<std::string>;        // ct.sent / ct.logs

// conftest.py:22-23. DIRS by int N=0 E=1 S=2 W=3; OFF the (dx, dy) of each.
inline const std::array<D, 4> DIRS{D::NORTH, D::EAST, D::SOUTH, D::WEST};
inline constexpr std::array<XY, 4> OFF{{{0, -1}, {1, 0}, {0, 1}, {-1, 0}}};

// conftest.py:77. Direction int d such that one wrapped step from a in d lands on b, else nullopt (None).
inline std::optional<int> dir_between(XY a, XY b, int w, int h)
{
    for (int d = 0; d < 4; ++d) {
        const XY next{((a.first + OFF[d].first) % w + w) % w, ((a.second + OFF[d].second) % h + h) % h};
        if (next == b) return d;
    }
    return std::nullopt;
}

// One entry of FakeCt::parts, Python's tuple (dragon_id, Team, Direction, is_head): [0] id, [1] team,
// [2] facing, [3] is_head.
struct Part {
    int id = 0;
    Team team = Team::A;
    D facing = D::NORTH;
    bool is_head = false;
    bool operator==(const Part&) const = default;
};

class FakeCt;

namespace detail {
// std::cout's buffer while a PT_TEST runs (or once a FakeCt was used outside one): splits the printed text
// into lines and hands each to the collecting FakeCt; with no collector, passes it to the real stdout.
class Router : public std::streambuf {
public:
    FakeCt* target = nullptr;
    std::streambuf* passthrough = nullptr;   // cout's buffer before install()
    bool installed = false;
    std::string line;                        // the line being printed, not yet ended by '\n'

    void install()
    {
        if (installed) return;
        passthrough = std::cout.rdbuf(this);
        installed = true;
    }
    void uninstall()
    {
        flush_line();
        if (!installed) return;
        if (std::cout.rdbuf() == this) std::cout.rdbuf(passthrough);
        installed = false;
    }
    // A partial line (no '\n' yet) is delivered as it is: used before the collector changes.
    void flush_line()
    {
        if (!line.empty()) deliver(line);
        line.clear();
    }
    void retarget(FakeCt* t)
    {
        if (t != target) flush_line();
        target = t;
    }
    inline void deliver(const std::string& text);   // defined after FakeCt

protected:
    int overflow(int c) override
    {
        if (c != traits_type::eof()) put(static_cast<char>(c));
        return traits_type::not_eof(c);
    }
    std::streamsize xsputn(const char* s, std::streamsize n) override
    {
        for (std::streamsize i = 0; i < n; ++i) put(s[i]);
        return n;
    }
    int sync() override
    {
        if (target == nullptr && passthrough != nullptr) passthrough->pubsync();
        return 0;
    }

private:
    void put(char c)
    {
        if (c == '\n') {
            deliver(line);
            line.clear();
        } else {
            line += c;
        }
    }
};
inline Router& router()
{
    static Router r;
    return r;
}
}  // namespace detail

// conftest.py:84. helper.Controller stand-in. Board state is plain containers the test edits directly.
// Python keyword arguments: pass positionally (same order as Python's signature) or assign the public field
// right after construction (before set_body / place, which read dragon_id and team).
class FakeCt {
public:
    int w, h;
    XY head_xy;
    int length;
    int dragon_id;
    Team team;
    D heading;
    int pearl_time;
    std::map<XY, Part> parts;               // (x, y) -> Part
    std::set<XY> pearls;                    // (x, y)
    std::set<XYD> kelp;                     // (x, y, d): the edge on side d of tile (x, y); either side works
    std::map<XYD, int> portals;             // (x, y, d) -> portal id; either side works
    Strs logs;                              // output_log lines, "LOG " stripped
    Strs sent;                              // everything else printed: "MOVE N", "MOVE NNE", "SPLIT 2", "SONAR N 123"
    int unit_count = 1;                     // our team's dragons; can_split needs unit_count < unit_limit
    int unit_limit = 10;
    std::vector<std::uint64_t> sonar_in;    // the words get_sonar_messages returns
    unswbc::SonarEchoes echoes{};           // what get_sonar_echoes returns (sonar echo totals)

    FakeCt(int w, int h, XY head, int length = 3, int dragon_id = 0, Team team = Team::A, D heading = D::NORTH,
           int pearl_time = 5)
        : w(w), h(h), head_xy(head), length(length), dragon_id(dragon_id), team(team), heading(heading),
          pearl_time(pearl_time), ctl_(dragon_id, team, heading, unswbc::Vision(), 10)
    {
    }
    // Python never copies a FakeCt (it aliases): pass it by reference. Moving keeps the output routing.
    FakeCt(const FakeCt&) = delete;
    FakeCt& operator=(const FakeCt&) = delete;
    FakeCt(FakeCt&& o) noexcept
        : w(o.w), h(o.h), head_xy(o.head_xy), length(o.length), dragon_id(o.dragon_id), team(o.team),
          heading(o.heading), pearl_time(o.pearl_time), parts(std::move(o.parts)), pearls(std::move(o.pearls)),
          kelp(std::move(o.kelp)), portals(std::move(o.portals)), logs(std::move(o.logs)), sent(std::move(o.sent)),
          unit_count(o.unit_count), unit_limit(o.unit_limit), sonar_in(std::move(o.sonar_in)), echoes(o.echoes),
          ctl_(std::move(o.ctl_))
    {
        if (detail::router().target == &o) detail::router().target = this;
    }
    ~FakeCt()
    {
        if (detail::router().target == this) {
            detail::router().flush_line();
            detail::router().target = nullptr;
        }
    }

    // The real Controller built from the current fields; from now on what is printed lands in this
    // FakeCt's sent / logs. Re-call (or re-convert) after editing fields: the next turn sees the edits.
    unswbc::Controller& ctl()
    {
        detail::router().install();
        detail::router().retarget(this);
        ctl_.head = unswbc::DragonPart(unswbc::Position(head_xy.first, head_xy.second), dragon_id, team, heading, true);
        ctl_.length = length;
        ctl_.unit_count = unit_count;
        ctl_.unit_limit = unit_limit;
        ctl_.sonar_messages = sonar_in;
        ctl_.sonar_echoes = echoes;
        ctl_.vision = build_vision();
        return ctl_;
    }
    operator unswbc::Controller&() { return ctl(); }

    // conftest.py:149. The 49 tiles around the head, row by row from the top left, wrapped.
    const std::vector<unswbc::Tile>& get_tiles() { return ctl().get_tiles(); }

    // conftest.py:137. The edge on side d of (x, y): kelp or portal if listed on either side, else empty.
    unswbc::Edge _edge(int x, int y, int d) const
    {
        const XYD here{x, y, d};
        const XYD other{((x + OFF[d].first) % w + w) % w, ((y + OFF[d].second) % h + h) % h, (d + 2) & 3};
        const bool horizontal = d == 0 || d == 2;
        for (const XYD& key : {here, other}) {
            if (kelp.count(key)) return unswbc::Edge(horizontal, unswbc::EdgeType::KELP);
            auto p = portals.find(key);
            if (p != portals.end()) return unswbc::Edge(horizontal, unswbc::EdgeType::PORTAL, p->second);
        }
        return unswbc::Edge(horizontal, unswbc::EdgeType::EMPTY);
    }

    // conftest.py:166. Put a dragon on the board. xys is head first. A body segment faces the previous tile
    // (towards the head); pass facings {{(x, y), D}} for segments that aren't grid neighbours (portal
    // crossings). Throws std::invalid_argument (Python ValueError) for non-neighbours without a facing.
    void place(const std::vector<XY>& xys, int id, Team t, std::optional<D> head_dir = std::nullopt,
               const std::map<XY, D>& facings = {})
    {
        for (std::size_t i = 0; i < xys.size(); ++i) {
            const XY xy = xys[i];
            D facing = D::NORTH;
            if (auto f = facings.find(xy); f != facings.end()) {
                facing = f->second;
            } else if (i == 0) {
                if (head_dir) {
                    facing = *head_dir;
                } else {
                    auto d = dir_between(xys.at(1), xy, w, h);   // Python xys[1]: IndexError on a 1-tile dragon
                    facing = d ? DIRS[*d] : D::NORTH;
                }
            } else {
                auto d = dir_between(xy, xys[i - 1], w, h);
                if (!d)
                    throw std::invalid_argument("(" + std::to_string(xy.first) + ", " + std::to_string(xy.second) +
                                                ") not a neighbour of the previous tile; pass facings");
                facing = DIRS[*d];
            }
            parts[xy] = Part{id, t, facing, i == 0};
        }
    }

    // conftest.py:189. Replace our own dragon: head at xys[0], length xys.size(), heading derived unless given.
    void set_body(const std::vector<XY>& xys, std::optional<D> head_dir = std::nullopt,
                  const std::map<XY, D>& facings = {})
    {
        for (auto it = parts.begin(); it != parts.end();) {
            if (it->second.id == dragon_id) it = parts.erase(it);
            else ++it;
        }
        place(xys, dragon_id, team, head_dir, facings);
        head_xy = xys.at(0);
        length = static_cast<int>(xys.size());
        heading = parts.at(head_xy).facing;
    }

private:
    unswbc::Controller ctl_;

    unswbc::Vision build_vision() const
    {
        std::vector<unswbc::Tile> tiles;
        std::unordered_map<unswbc::Position, std::size_t, unswbc::PositionHash> index;
        tiles.reserve(49);
        for (int dy = -3; dy <= 3; ++dy) {
            for (int dx = -3; dx <= 3; ++dx) {
                const int x = ((head_xy.first + dx) % w + w) % w, y = ((head_xy.second + dy) % h + h) % h;
                std::optional<unswbc::DragonPart> part;
                if (auto p = parts.find({x, y}); p != parts.end())
                    part = unswbc::DragonPart(unswbc::Position(x, y), p->second.id, p->second.team, p->second.facing,
                                              p->second.is_head);
                std::array<unswbc::Edge, 4> edges{_edge(x, y, 0), _edge(x, y, 1), _edge(x, y, 2), _edge(x, y, 3)};
                index.emplace(unswbc::Position(x, y), tiles.size());   // a map under 7 wide: first one wins
                tiles.emplace_back(unswbc::Position(x, y), part, pearl_time, pearls.count({x, y}) != 0, edges);
            }
        }
        return unswbc::Vision(std::move(tiles), std::move(index));
    }
};

inline void detail::Router::deliver(const std::string& text)
{
    if (target == nullptr) {
        if (passthrough != nullptr) {
            passthrough->sputn(text.data(), static_cast<std::streamsize>(text.size()));
            passthrough->sputc('\n');
        }
    } else if (text == "LOG") {
        target->logs.push_back("");
    } else if (text.rfind("LOG ", 0) == 0) {
        target->logs.push_back(text.substr(4));
    } else {
        target->sent.push_back(text);
    }
}

// ---- hyperparameters: every hp:: value, for HpGuard and reset() ----
// Keep in step with hyperparameters.hpp (PT_TEST pt_fake__hp_list_matches_hyperparameters checks it).
#define PT_HP_FIELDS(X)                                                                                            \
    X(int, PEARL_RADIUS) X(int, MEMORY_PEARL_RADIUS) X(int, MEMORY_PEARL_BUDGET) X(int, PEARL_VETO_ROUNDS)        \
    X(int, ROOM_TILES) X(int, QUEEN_ROOM_TILES) X(int, ROOM_LENGTH_MARGIN) X(int, QUEEN_UNSURE_EXTRA)              \
    X(int, QUEEN_FOG_TILES)                                                                                        \
    X(int, QUEEN_SPRINT_RADIUS) X(int, QUEEN_FALLBACK_SPLIT) X(int, QUEEN_SPLIT_UNTIL_ROUND)                       \
    X(int, SPLIT_UNTIL_ROUND) X(int, SPLIT_MIN_LEN) X(int, SPLIT_CHILD_LEN) X(int, EAT_FIRST_MARGIN)               \
    X(int, PAST_FEW_ROUNDS) X(int, EAT_FIRST_MAX_STEPS) X(int, TRAIL_GAP) X(bool, IDLE_SPLIT)                      \
    X(int, SPLIT_BEFORE_ROUND) X(int, SPLIT_MIN_LENGTH) X(int, SPRINT_ATTACK_MAX_STEPS) X(int, CHASE_RADIUS)       \
    X(bool, TRADE_ATTACK)                                                                                          \
    X(bool, ATTACK_ENEMY_DROPS)                                                                                    \
    X(bool, TAIL_ATTACK)                                                                                           \
    X(bool, FRIENDLY_CHECK) X(int, SPRINT_MAX_CHECKS) X(bool, EXPLORE) X(int, EXPLORE_RADIUS)                      \
    X(int, EXPLORE_TRIES) X(int, EXPLORE_BLACKLIST_ROUNDS)                                                      \
    X(int, EXPLORE_STICKY_MARGIN) X(int, EXPLORE_PROBE_BLACKLIST_ROUNDS)                                         \
    X(bool, HEXPLORE) X(double, HEXPLORE_W_NEW) X(double, HEXPLORE_W_STALE) X(int, HEXPLORE_STALE_ROUNDS)          \
    X(double, HEXPLORE_W_FRONTIER) X(double, HEXPLORE_W_SPAWN) X(int, HEXPLORE_MAX_PATH) X(int, MERGE_ROUNDS)      \
    X(int, MERGE_TARGET_MAX_AGE)                                                                                   \
    X(int, MERGE_WALK_MAX_NODES) X(int, QUEEN_POS_MAX_AGE) X(int, ENEMY_REPORT_MAX_AGE)                            \
    X(int, ENEMY_REPORT_RADIUS) X(bool, PEARL_CLAIMS) X(int, PEARL_CLAIM_ROUNDS) X(bool, POCKET_CLAIM_ALL)         \
    X(bool, PORTAL_PROBE)                                                                                          \
    X(int, PORTAL_SMALL_LENGTH) X(bool, ROUTES) X(int, ROUTE_MAX_PEARLS) X(int, ROUTE_CANDIDATES)                  \
    X(int, ROUTE_CHECKS) X(int, ROUTE_WALKS) X(int, ROUTE_LEG_SLACK) X(int, ROUTE_LEG_MAX_TILES)                   \
    X(bool, POCKET_ROUTES) X(int, POCKET_MIN_PEARLS) X(int, POCKET_MAX_UNITS) X(int, ESCAPE_FOG_TILES)             \
    X(bool, PROBABLE_PEARL)                                                                                        \
    X(int, PROBABLE_SPAWN_HORIZON) X(int, PROBABLE_STALE_ROUNDS) X(int, PROBABLE_BLACKLIST_ROUNDS)                 \
    X(int, PROBABLE_BLOCKED_TURNS) X(bool, CHILD_TASK) X(int, TASK_K) X(int, TASK_KMEANS_ITERS)                \
    X(int, TASK_BLOCKED_TURNS) X(int, TASK_PORTAL_FACTOR)                    \
    X(int, TASK_RETARGET_RADIUS) X(int, TASK_RETARGETS) X(int, TASK_TIME_FACTOR)                          \
    X(int, BODY_VACATE_SLACK) X(double, ENOPTL_RECOVERY) X(double, ENOPTL_ALPHA_CROSS)                             \
    X(double, ENOPTL_ALPHA_ADJ) X(bool, PSEUDO_QUEEN) X(int, PSEUDO_QUEEN_ROUND) X(int, PSEUDO_QUEEN_LENGTH)

// Every hp:: value and config::DEBUG, as they are when it is made.
struct HpSnapshot {
#define PT_HP_SAVE(T, NAME) T NAME = hp::NAME;
    PT_HP_FIELDS(PT_HP_SAVE)
#undef PT_HP_SAVE
    bool DEBUG = config::DEBUG;
    void restore() const
    {
#define PT_HP_LOAD(T, NAME) hp::NAME = NAME;
        PT_HP_FIELDS(PT_HP_LOAD)
#undef PT_HP_LOAD
        config::DEBUG = DEBUG;
    }
};
// The defaults: hp:: values are constant-initialised, so this static copy sees hyperparameters.hpp's values.
inline const HpSnapshot hp_defaults{};

// monkeypatch.setattr(hyperparameters, ...) inside a scope: restores every hp:: value and config::DEBUG.
// A PT_TEST restores them at the end anyway; use this for a change that must end before the test does.
struct HpGuard {
    HpSnapshot saved{};
    HpGuard() = default;
    HpGuard(const HpGuard&) = delete;
    HpGuard& operator=(const HpGuard&) = delete;
    ~HpGuard() { saved.restore(); }
};

// The autouse fixtures (conftest.py:28-73) plus the C++ state that would leak from one test to the next.
// PT_TEST runs it before and after the body; call it at the top of each loop pass of a ported
// @pytest.mark.parametrize (pytest gives every parameter fresh fixtures).
// The safety and pathfinding turn caches are keyed by the Map's address and the round (Python: `m is`). A
// test's second Map can sit at a dead first Map's address (a scoped block, a reassigned variable, a
// temporary) and would then read the first Map's cached results. Call fresh_board() before building another
// Map in the same round after a search ran on the first (a new Map in Python is a new identity).
inline void fresh_board()
{
    safety::clear_cache();
    pathfinding::clear_cache();
    pearls::clear_ally_cache();                // spec 2026-10-08-ally-closer-pearl §1: keyed by Map and round too
}

inline void reset()
{
    enemy_length::enemies.table.clear();       // fresh_enemy_table
    intel::board.reset();                      // fresh_intel
    pearls::veto.clear();                      // fresh_pearl_veto
    pearls::ally_rejected.clear();             // spec 2026-10-09-ally-rejected-memory: per dragon, like veto
    intel::claimed.clear();                    // fresh_pearl_claims (pearls::claimed is the same dict)
    portalprobe::probe.reset();                // fresh_portal_probe
    // C++ only: per-turn caches and per-process globals the Python tests got fresh or reset themselves
    safety::clear_cache();
    safety::friendly_log.clear();
    pathfinding::clear_cache();
    pearls::clear_ally_cache();                // ally_closer's per-turn searches
    explorer::ally_log.clear();
    explorer::reset();                         // blacklist / kept target (spec 2026-10-05-explore-target)
    checks::log.clear();
    actions::_sent.reset();                    // actions.take() in setup_function
    normal_turn::pocket_left = 0;
    normal_turn::unit_limit = 0;
    routes::checks = 0;
    routes::escape_fails = 0;
    routes::no_pearl = false;
    communication::merge_target = communication::MergeTarget();
    probable::target = -1;
    probable::blocked = 0;
    probable::blacklist.clear();
    symmetry::sym.reset();
    childtask::reset();                        // spec 2026-10-06-child-task
    pseudoqueen::active = false;               // spec 2026-10-09-pseudo-queen §1: main sets it per turn
    hp_defaults.restore();
    config::DEBUG = false;
    unswbc::game = nullptr;
    unswbc::ct = nullptr;
    detail::router().retarget(nullptr);
}

// Text printed to std::cout while f runs (Python capsys.readouterr().out). It takes everything, FakeCt
// output included: a FakeCt used inside f gets no sent / logs.
template <class F> std::string capture(F&& f)
{
    std::ostringstream buf;
    std::streambuf* old = std::cout.rdbuf(buf.rdbuf());
    try {
        f();
    } catch (...) {
        std::cout.rdbuf(old);
        throw;
    }
    std::cout.rdbuf(old);
    return buf.str();
}

// Python str.split() (runs of whitespace) and str.startswith, for asserts on ct.sent / ct.logs lines:
// std::stoull(split(ct.sent[0])[2]) is Python's int(ct.sent[0].split()[2]).
inline Strs split(const std::string& s)
{
    Strs out;
    std::istringstream in(s);
    for (std::string w; in >> w;) out.push_back(w);
    return out;
}
inline bool startswith(const std::string& s, const std::string& prefix) { return s.rfind(prefix, 0) == 0; }

// A PyDict's (key, value) pairs in insertion order, for CHECK_EQ against a Python dict literal.
template <class Dict> auto items(const Dict& d)
{
    std::vector<std::pair<std::decay_t<decltype(d.begin()->first)>, std::decay_t<decltype(d.begin()->second)>>> out;
    for (const auto& kv : d) out.emplace_back(kv.first, kv.second);
    return out;
}

// actions.take()'s value as Python's tuple: ("move", [D...]) / ("split", k). Compare with ==.
inline actions::Action move_action(std::vector<D> dirs) { return actions::Action{"move", std::move(dirs), 0}; }
inline actions::Action split_action(int k) { return actions::Action{"split", {}, k}; }

namespace detail {
// PT_TEST's body runner: reset, run, reset; an exception is a failed check, not an aborted run.
inline void run_test(const char* name, void (*body)())
{
    router().install();
    reset();
    try {
        body();
    } catch (const std::exception& e) {
        ++check::failures;
        std::fprintf(stderr, "%s: uncaught exception: %s\n", name, e.what());
    } catch (...) {
        ++check::failures;
        std::fprintf(stderr, "%s: uncaught exception\n", name);
    }
    reset();
    router().uninstall();
}
}  // namespace detail

}  // namespace pt

// TEST(name) with pt::reset() before and after the body (the autouse fixtures).
#define PT_TEST(name)                                                                                              \
    static void name##_pt_body();                                                                                  \
    TEST(name) { pt::detail::run_test(#name, name##_pt_body); }                                                    \
    static void name##_pt_body()

// Python tuple equality for actions.take() results (std::optional<Action> == Action finds it by ADL).
namespace actions {
inline bool operator==(const Action& a, const Action& b) { return a.kind == b.kind && a.dirs == b.dirs && a.k == b.k; }
}  // namespace actions

// ---- CHECK_EQ printing, Python repr style. Declared first so nested containers find each other. ----
template <class T> std::ostream& operator<<(std::ostream& os, const std::vector<T>& v);
template <class T> std::ostream& operator<<(std::ostream& os, const std::optional<T>& v);
template <class A, class B> std::ostream& operator<<(std::ostream& os, const std::pair<A, B>& v);
template <class... T> std::ostream& operator<<(std::ostream& os, const std::tuple<T...>& v);
template <class T, class C> std::ostream& operator<<(std::ostream& os, const std::set<T, C>& v);
template <class K, class V, class C> std::ostream& operator<<(std::ostream& os, const std::map<K, V, C>& v);
inline std::ostream& operator<<(std::ostream& os, std::nullopt_t) { return os << "None"; }
inline std::ostream& operator<<(std::ostream& os, unswbc::Team t) { return os << static_cast<char>(t.value); }
inline std::ostream& operator<<(std::ostream& os, const unswbc::Position& p)
{
    return os << "(" << p.x << ", " << p.y << ")";
}
inline std::ostream& operator<<(std::ostream& os, const pt::Part& p)
{
    return os << "(" << p.id << ", " << p.team << ", " << p.facing << ", " << (p.is_head ? "True" : "False") << ")";
}
inline std::ostream& operator<<(std::ostream& os, const actions::Action& a)
{
    if (a.kind == "split") return os << "('split', " << a.k << ")";
    os << "('" << a.kind << "', [";
    for (std::size_t i = 0; i < a.dirs.size(); ++i) os << (i ? ", " : "") << a.dirs[i];
    return os << "])";
}
namespace pt::detail {
template <class T> void put(std::ostream& os, const T& x) { os << x; }
inline void put(std::ostream& os, const std::string& s) { os << "'" << s << "'"; }
inline void put(std::ostream& os, bool b) { os << (b ? "True" : "False"); }
template <class It> void put_seq(std::ostream& os, It b, It e, const char* open, const char* close)
{
    os << open;
    for (It it = b; it != e; ++it) {
        if (it != b) os << ", ";
        put(os, *it);
    }
    os << close;
}
}  // namespace pt::detail
template <class T> std::ostream& operator<<(std::ostream& os, const std::vector<T>& v)
{
    pt::detail::put_seq(os, v.begin(), v.end(), "[", "]");
    return os;
}
template <class T> std::ostream& operator<<(std::ostream& os, const std::optional<T>& v)
{
    if (!v) return os << "None";
    pt::detail::put(os, *v);
    return os;
}
template <class A, class B> std::ostream& operator<<(std::ostream& os, const std::pair<A, B>& v)
{
    os << "(";
    pt::detail::put(os, v.first);
    os << ", ";
    pt::detail::put(os, v.second);
    return os << ")";
}
template <class... T> std::ostream& operator<<(std::ostream& os, const std::tuple<T...>& v)
{
    os << "(";
    std::size_t i = 0;
    std::apply([&](const auto&... xs) { ((os << (i++ ? ", " : ""), pt::detail::put(os, xs)), ...); }, v);
    return os << (sizeof...(T) == 1 ? ",)" : ")");
}
template <class T, class C> std::ostream& operator<<(std::ostream& os, const std::set<T, C>& v)
{
    if (v.empty()) return os << "set()";
    pt::detail::put_seq(os, v.begin(), v.end(), "{", "}");
    return os;
}
template <class K, class V, class C> std::ostream& operator<<(std::ostream& os, const std::map<K, V, C>& v)
{
    os << "{";
    bool first = true;
    for (const auto& [k, x] : v) {
        os << (first ? "" : ", ");
        first = false;
        pt::detail::put(os, k);
        os << ": ";
        pt::detail::put(os, x);
    }
    return os << "}";
}
