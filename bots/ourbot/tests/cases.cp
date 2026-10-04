// The golden-case runner: see cases.hh. Blobs are read with zlib (gzopen / gzread), linked by build.sh.
#include "cases.hh"
#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <set>
#include <sstream>
#include <stdexcept>
#include <zlib.h>

namespace cases {

namespace fs = std::filesystem;
using Kind = Val::Kind;

// ---- CaseCtx ----

CaseCtx::CaseCtx(const std::string& qualname, Val args) : args_(std::move(args)), qualname_(qualname)
{
    const bool shape = args_.kind() == Kind::Tuple && args_.items().size() == 3 &&
                       args_.items()[0].kind() == Kind::Tuple && args_.items()[1].kind() == Kind::Dict &&
                       args_.items()[2].kind() == Kind::List;
    if (!shape) throw CaseDrop{"ARGS is not ((positional...),{kw},[implicit...])"};
    const auto& pos = args_.items()[0].items();
    const auto& implicit = args_.items()[2].items();
    for (std::size_t i = 0; i < pos.size(); ++i) {
        Slot s;
        s.what = "arg " + std::to_string(i);
        s.orig = &pos[i];
        pos_.push_back(std::move(s));
    }
    for (const auto& kv : args_.items()[1].dict_items()) {
        if (kv.first.kind() != Kind::Str) throw CaseDrop{"ARGS: a keyword that is no str"};
        Slot s;
        s.what = "kw " + kv.first.as_str();
        s.orig = &kv.second;
        kw_.emplace_back(kv.first.as_str(), std::move(s));
    }
    for (std::size_t j = 0; j < implicit.size(); ++j) {
        Slot s;
        s.what = "implicit " + std::to_string(j);
        s.orig = &implicit[j];
        implicit_.push_back(std::move(s));
    }
    // Maps first: the world's &arg<i> and a Search's m resolve to them
    ids_.assign(pos_.size() + implicit_.size(), nullptr);
    const std::string init = ".__init__";
    const bool ctor = qualname_.size() > init.size() &&
                      qualname_.compare(qualname_.size() - init.size(), init.size(), init) == 0;
    auto is_map = [](const Val& v) { return v.kind() == Kind::Obj && v.obj_type() == "Map"; };
    for (std::size_t i = 0; i < pos_.size(); ++i) {
        const Val& v = *pos_[i].orig;
        if (!is_map(v)) continue;
        if (i == 0 && ctor && v.fields().empty()) continue;           // a constructor's self: init_self
        ids_[i] = &typed<mapping::Map>(pos_[i]);
    }
    for (std::size_t j = 0; j < implicit_.size(); ++j) {
        if (!is_map(*implicit_[j].orig)) throw CaseDrop{"implicit " + std::to_string(j) + " is not a Map"};
        ids_[pos_.size() + j] = &typed<mapping::Map>(implicit_[j]);
    }
}

CaseCtx::Slot& CaseCtx::pos_slot(int i)
{
    if (i < 0 || i >= n_args())
        throw AdapterError{"arg " + std::to_string(i) + " requested, the call has " + std::to_string(n_args())};
    return pos_[static_cast<std::size_t>(i)];
}

CaseCtx::Slot& CaseCtx::kw_slot(const std::string& name)
{
    for (auto& kv : kw_)
        if (kv.first == name) return kv.second;
    throw AdapterError{"kw " + name + " requested, the call has no such keyword"};
}

std::vector<std::string> CaseCtx::kw_names() const
{
    std::vector<std::string> out;
    for (const auto& kv : kw_) out.push_back(kv.first);
    return out;
}

bool CaseCtx::has_kw(const std::string& name) const
{
    for (const auto& kv : kw_)
        if (kv.first == name) return true;
    return false;
}

int CaseCtx::int_arg(int i)
{
    Slot& s = pos_slot(i);
    if (s.ptr != nullptr || s.pol != nullptr) return typed<int>(s);
    return decode_as<int>(*s.orig, s.what);
}

bool CaseCtx::bool_arg(int i)
{
    Slot& s = pos_slot(i);
    if (s.ptr != nullptr || s.pol != nullptr) return typed<bool>(s);
    return decode_as<bool>(*s.orig, s.what);
}

const policy::Policy& CaseCtx::policy_of(Slot& s)
{
    if (s.pol != nullptr) return *s.pol;
    if (s.ptr != nullptr) throw AdapterError{s.what + " is already requested as another type"};
    auto local = std::make_shared<std::optional<policy::Policy>>();
    try {
        s.pol = &world::decode_policy_arg(*s.orig, *local);
    } catch (const std::exception& e) {
        throw CaseDrop{s.what + ": " + e.what()};
    }
    bool same = false;
    try {                                        // an encoder throw here must never pass as "C++ threw"
        same = world::encode_policy_arg(*s.pol).str() == s.orig->str();
    } catch (const std::exception& e) {
        throw CaseDrop{s.what + ": the C++ codec can't re-encode it: " + e.what()};
    }
    if (!same) throw CaseDrop{s.what + ": the C++ codec does not round-trip it"};
    s.own = local;
    s.type = typeid(policy::Policy);
    const policy::Policy* p = s.pol;
    s.enc = [p] { return world::encode_policy_arg(*p); };
    s.check = [what = s.what](const Val& a) {
        std::optional<policy::Policy> tmp;
        try {
            (void)world::decode_policy_arg(a, tmp);
        } catch (const std::exception& e) {
            throw CaseDrop{what + ": " + e.what()};
        }
    };
    return *s.pol;
}

std::optional<pathfinding::VirtualBody>* CaseCtx::body_store()
{
    bodies_.emplace_back();
    return &bodies_.back();
}

namespace {
struct Global { const char* name; std::type_index type; void* ptr; };
// Every mutable world entry the tracer may write as a top-level &<module>.<name> (world.MODULES order;
// pearls.claimed is intel.claimed, so it never appears under its own name).
const std::vector<Global>& globals()
{
    static const std::vector<Global> g = {
        {"intel.board", typeid(intel::board), &intel::board},
        {"intel.claimed", typeid(intel::claimed), &intel::claimed},
        {"pearls.veto", typeid(pearls::veto), &pearls::veto},
        {"enemy_length.enemies", typeid(enemy_length::enemies), &enemy_length::enemies},
        {"portalprobe.probe", typeid(portalprobe::probe), &portalprobe::probe},
        {"communication.merge_target", typeid(communication::merge_target), &communication::merge_target},
        {"explorer.ally_log", typeid(explorer::ally_log), &explorer::ally_log},
        {"pathfinding._cache", typeid(pathfinding::_cache), &pathfinding::_cache},
        {"safety._safety_cache", typeid(safety::_safety_cache), &safety::_safety_cache},
        {"safety._enemy_cache", typeid(safety::_enemy_cache), &safety::_enemy_cache},
        {"safety._friendly_cache", typeid(safety::_friendly_cache), &safety::_friendly_cache},
        {"safety._friendly_heads", typeid(safety::_friendly_heads), &safety::_friendly_heads},
        {"safety.friendly_log", typeid(safety::friendly_log), &safety::friendly_log},
    };
    return g;
}
}  // namespace

void* CaseCtx::world_global(const std::string& name, std::type_index type, const std::string& what)
{
    for (const auto& g : globals()) {
        if (name != g.name) continue;
        if (g.type != type) throw AdapterError{what + " is &" + name + ", requested as another type"};
        return g.ptr;
    }
    throw CaseDrop{what + ": unknown reference &" + name};
}

Val CaseCtx::encode_args() const
{
    auto one = [](const Slot& s) { return s.enc ? s.enc() : *s.orig; };
    std::vector<Val> pos, implicit;
    Val::DictItems kw;
    for (const auto& s : pos_) pos.push_back(one(s));
    for (const auto& kv : kw_) kw.emplace_back(Val::str_(kv.first), one(kv.second));
    for (const auto& s : implicit_) implicit.push_back(one(s));
    return Val::tuple({Val::tuple(std::move(pos)), Val::dict(std::move(kw)), Val::list(std::move(implicit))});
}

std::string CaseCtx::after_args_problem(const Val& a)
{
    try {
        const bool shape = a.kind() == Kind::Tuple && a.items().size() == 3 && a.items()[0].kind() == Kind::Tuple &&
                           a.items()[1].kind() == Kind::Dict && a.items()[2].kind() == Kind::List &&
                           a.items()[0].items().size() == pos_.size() && a.items()[1].dict_items().size() == kw_.size() &&
                           a.items()[2].items().size() == implicit_.size();
        if (!shape) return "not the ARGS shape of this call";
        for (std::size_t i = 0; i < pos_.size(); ++i)
            if (pos_[i].check) pos_[i].check(a.items()[0].items()[i]);
        for (std::size_t i = 0; i < kw_.size(); ++i) {
            const auto& kv = a.items()[1].dict_items()[i];
            if (kv.first.kind() != Kind::Str || kv.first.as_str() != kw_[i].first) return "keywords differ";
            if (kw_[i].second.check) kw_[i].second.check(kv.second);
        }
        for (std::size_t j = 0; j < implicit_.size(); ++j)
            if (implicit_[j].check) implicit_[j].check(a.items()[2].items()[j]);
    } catch (const CaseDrop& d) {
        return d.reason;
    }
    return "";
}

// ---- registry ----

Registry& registry()
{
    static Registry r;
    return r;
}

Reg::Reg(const char* qualname, Adapter fn)
{
    if (!registry().emplace(qualname, std::move(fn)).second) {
        std::fprintf(stderr, "cases: %s is registered twice\n", qualname);
        std::abort();
    }
}

// ---- runner ----

std::vector<std::string> stdout_lines(const std::string& text)
{
    std::vector<std::string> out;
    std::size_t at = 0;
    while (at < text.size()) {
        const std::size_t nl = text.find('\n', at);
        if (nl == std::string::npos) {
            out.push_back(text.substr(at));
            break;
        }
        out.push_back(text.substr(at, nl - at));
        at = nl + 1;
    }
    return out;
}

namespace {

struct Case {
    std::string qualname, source, before, args, result, after, after_args, stdout_text;
};

bool is_sha(const std::string& s)
{
    return s.size() == 40 && s.find_first_not_of("0123456789abcdef") == std::string::npos;
}

// One .cases file: blocks of 6 lines. Throws std::runtime_error("<path>:<line>: ...") on any deviation.
std::vector<Case> read_cases(const fs::path& path, const std::string& qualname)
{
    std::ifstream in(path);
    if (!in) throw std::runtime_error(path.string() + ": cannot open");
    std::vector<Case> out;
    std::string line;
    int no = 0;
    auto bad = [&](const std::string& why) {
        throw std::runtime_error(path.string() + ":" + std::to_string(no) + ": " + why);
    };
    auto next = [&](const char* tag) {
        if (!std::getline(in, line)) bad(std::string("missing ") + tag + " line");
        ++no;
        const std::string t = std::string(tag) + " ";
        if (line.compare(0, t.size(), t) != 0) bad(std::string("expected ") + tag);
        return line.substr(t.size());
    };
    while (in.peek() != std::char_traits<char>::eof()) {
        Case c;
        const std::string head = next("CASE");
        const std::size_t sp = head.find(' ');
        if (sp == std::string::npos) bad("CASE <qualname> <source>");
        c.qualname = head.substr(0, sp);
        c.source = head.substr(sp + 1);
        if (c.qualname != qualname) bad("qualname " + c.qualname + " in the file of " + qualname);
        c.before = next("BEFORE");
        c.args = next("ARGS");
        c.result = next("RESULT");
        const std::string after = next("AFTER");
        const std::size_t sp2 = after.find(' ');
        if (sp2 == std::string::npos) bad("AFTER <world-sha1> <args-sha1>");
        c.after = after.substr(0, sp2);
        c.after_args = after.substr(sp2 + 1);
        c.stdout_text = next("STDOUT");
        if (!is_sha(c.before) || !is_sha(c.args) || !is_sha(c.after) || !is_sha(c.after_args)) bad("a malformed sha1");
        out.push_back(std::move(c));
    }
    return out;
}

// The blob's text, or nullopt if no blob dir has it. Throws std::runtime_error if it can't be opened, is
// not gzip (zlib would read it transparently), or fails to decompress (truncated, bad CRC).
std::optional<std::string> read_blob(const std::vector<std::string>& dirs, const std::string& sha)
{
    for (const auto& d : dirs) {
        const fs::path p = fs::path(d) / sha.substr(0, 2) / (sha + ".gz");
        if (!fs::exists(p)) continue;
        gzFile f = gzopen(p.string().c_str(), "rb");
        if (f == nullptr) throw std::runtime_error("cannot open " + p.string());
        std::string text;
        char buf[1 << 16];
        int n;
        while ((n = gzread(f, buf, sizeof buf)) > 0) text.append(buf, static_cast<std::size_t>(n));
        int errnum = Z_OK;
        const std::string zmsg = gzerror(f, &errnum);
        const bool direct = gzdirect(f) != 0;
        const int closed = gzclose(f);
        if (n < 0 || errnum != Z_OK || closed != Z_OK)
            throw std::runtime_error("gzip error in " + p.string() + (zmsg.empty() ? "" : ": " + zmsg));
        if (direct) throw std::runtime_error(p.string() + " is not gzip");
        return text;
    }
    return std::nullopt;
}

// std::cout into a buffer for the adapter call; restored on any exit.
class CoutCapture {
    std::ostringstream buf_;
    std::streambuf* old_;
public:
    CoutCapture() : old_(std::cout.rdbuf(buf_.rdbuf()))
    {
        // the stream state an earlier case's port code may have left (std::hex, a fill, a bad bit)
        std::cout.clear();
        std::cout.flags(std::ios_base::skipws | std::ios_base::dec);
        std::cout.precision(6);
        std::cout.width(0);
        std::cout.fill(' ');
    }
    ~CoutCapture() { std::cout.rdbuf(old_); }
    CoutCapture(const CoutCapture&) = delete;
    CoutCapture& operator=(const CoutCapture&) = delete;
    std::string text() const { return buf_.str(); }
};

// text, or a 300-character window of it around offset `at` (the first difference)
std::string clip(const std::string& text, std::size_t at = 0)
{
    constexpr std::size_t W = 300;
    if (text.size() <= W) return text;
    const std::size_t start = at > 100 ? std::min(at - 100, text.size() - W) : 0;
    return (start > 0 ? "..." : "") + text.substr(start, W) + (start + W < text.size() ? "..." : "");
}
std::size_t first_diff_at(const std::string& a, const std::string& b)
{
    std::size_t i = 0;
    while (i < a.size() && i < b.size() && a[i] == b[i]) ++i;
    return i;
}
std::string pair_text(const std::string& py, const std::string& cpp)
{
    const std::size_t at = first_diff_at(py, cpp);
    return "python " + clip(py, at) + " | c++ " + clip(cpp, at);
}

// The path of the first difference between two values that differ: object fields `.name`, str dict
// keys `.key`, other keys `[key]`, sequence items `[i]`. It stops where kinds, types, field names,
// keys or lengths differ, or at scalars, and gives the two values there.
void diff_path(const Val& a, const Val& b, std::string& path, std::string& as, std::string& bs)
{
    auto join = [&](const std::string& part) { path += (path.empty() || part[0] == '[') ? part : "." + part; };
    if (a.kind() == b.kind()) {
        switch (a.kind()) {
            case Kind::Obj:
                if (a.obj_type() == b.obj_type() && a.fields().size() == b.fields().size()) {
                    bool names = true;
                    for (std::size_t i = 0; i < a.fields().size(); ++i)
                        names = names && a.fields()[i].first == b.fields()[i].first;
                    if (names)
                        for (std::size_t i = 0; i < a.fields().size(); ++i)
                            if (a.fields()[i].second.str() != b.fields()[i].second.str()) {
                                join(a.fields()[i].first);
                                return diff_path(a.fields()[i].second, b.fields()[i].second, path, as, bs);
                            }
                }
                break;
            case Kind::Dict:
                if (a.dict_items().size() == b.dict_items().size())
                    for (std::size_t i = 0; i < a.dict_items().size(); ++i) {
                        const auto& x = a.dict_items()[i];
                        const auto& y = b.dict_items()[i];
                        if (x.first.str() != y.first.str()) break;
                        if (x.second.str() != y.second.str()) {
                            join(x.first.kind() == Kind::Str ? x.first.as_str() : "[" + x.first.str() + "]");
                            return diff_path(x.second, y.second, path, as, bs);
                        }
                    }
                break;
            case Kind::List:
            case Kind::Tuple:
            case Kind::Set:
                if (a.items().size() == b.items().size())
                    for (std::size_t i = 0; i < a.items().size(); ++i)
                        if (a.items()[i].str() != b.items()[i].str()) {
                            join("[" + std::to_string(i) + "]");
                            return diff_path(a.items()[i], b.items()[i], path, as, bs);
                        }
                break;
            default:
                break;
        }
    }
    as = a.str();
    bs = b.str();
}
std::string diff_text(const std::string& root, const std::string& py, const std::string& cpp)
{
    std::string path = root, as = py, bs = cpp;
    try {
        diff_path(Val::parse(py), Val::parse(cpp), path, as, bs);
    } catch (const std::exception&) {
        path = root;                        // not parseable: show the texts
        as = py;
        bs = cpp;
    }
    return "first difference at " + (path.empty() ? std::string("<top>") : path) + ": " + pair_text(as, bs);
}
// The AFTER args differ: name the part (args / kw / implicit) and the path inside it.
std::string args_diff_text(const std::string& py, const std::string& cpp)
{
    try {
        const Val a = Val::parse(py), b = Val::parse(cpp);
        if (a.kind() == Kind::Tuple && b.kind() == Kind::Tuple && a.items().size() == 3 && b.items().size() == 3) {
            const char* names[3] = {"args", "kw", "implicit"};
            for (std::size_t i = 0; i < 3; ++i)
                if (a.items()[i].str() != b.items()[i].str())
                    return diff_text(names[i], a.items()[i].str(), b.items()[i].str());
        }
    } catch (const std::exception&) {
    }
    return diff_text("", py, cpp);
}

struct Outcome {
    enum Kind { Match, Mismatch, Drop, Error, Retired } kind;
    std::string detail;                     // the mismatch report, the drop reason, or the error
};

// One retired.txt line: which cases of a qualname are retired (see cases.hh), and why.
struct Retire {
    bool all = false;                       // every case; else those whose BEFORE world has module.field == value,
    std::string module, field, value, reason;
    std::string args_has;                   // or (when set) those whose ARGS text contains it
    // world: a decoded BEFORE world, args: the ARGS text. False if the world has no such field (the case then
    // runs as usual).
    bool matches(const Val& world, const std::string& args) const
    {
        if (!args_has.empty()) return args.find(args_has) != std::string::npos;
        auto field_of = [](const Val& obj, const std::string& name) -> const Val* {
            if (obj.kind() != Kind::Obj) return nullptr;
            for (const auto& f : obj.fields())
                if (f.first == name) return &f.second;
            return nullptr;
        };
        const Val* mod = field_of(world, module);
        const Val* v = mod != nullptr ? field_of(*mod, field) : nullptr;
        return v != nullptr && v->str() == value;
    }
};

// A blob that is missing, unreadable or corrupt: the gate is misconfigured, so this is no drop.
struct CaseError { std::string msg; };

Val parse_blob(const std::string& text, const char* what)
{
    try {
        return Val::parse(text);
    } catch (const std::exception& e) {
        throw CaseError{std::string(what) + ": corrupt blob: " + e.what()};
    }
}

// One run of a case from a clean reload of BEFORE. fresh_twin picks the cached_twin interpretation (see
// CaseCtx::fresh_twin); *twin_seen is set when the adapter found a twin.
// when: a retired.txt condition for this qualname (nullptr = none); a BEFORE world it matches is Retired, unrun.
Outcome run_case_once(const Case& c, const Adapter& adapter, const Options& o, const Retire* when, bool fresh_twin,
                      bool* twin_seen)
{
    try {
        auto blob = [&](const std::string& sha, const char* what) {
            std::optional<std::string> t;
            try {
                t = read_blob(o.blobs, sha);
            } catch (const std::exception& e) {
                throw CaseError{std::string(what) + ": " + e.what()};
            }
            if (!t) throw CaseError{std::string(what) + ": blob " + sha + " not found"};
            return *t;
        };
        const std::string before = blob(c.before, "BEFORE");
        const Val before_v = parse_blob(before, "BEFORE");
        const std::string args = blob(c.args, "ARGS");
        if (when != nullptr && when->matches(before_v, args)) return {Outcome::Retired, ""};
        const std::string after = blob(c.after, "AFTER"), after_args = blob(c.after_args, "AFTER args");
        CaseCtx ctx(c.qualname, parse_blob(args, "ARGS"));
        ctx.set_fresh_twin(fresh_twin);
        // Port code may reach the engine through helper.hpp's unswbc::ct / unswbc::game, which nothing in a
        // case sets: null them (and the storage helper's init() owns) so a pointer left by an earlier case
        // or test can't leak into this one. An adapter that needs them points them at its own objects.
        unswbc::ct = nullptr;
        unswbc::game = nullptr;
        unswbc::parse_util::controller_storage.reset();
        unswbc::parse_util::game_storage.reset();
        try {
            world::load_world(before_v, ctx.identity());     // resets every world global
        } catch (const std::exception& e) {
            throw CaseDrop{std::string("BEFORE: ") + e.what()};
        }
        if (world::encode_world(ctx.identity()) != before) throw CaseDrop{"BEFORE: the C++ world does not round-trip it"};

        Val result = Val::none();
        bool threw = false;
        std::string what, adapter_error, printed;
        {
            CoutCapture cap;
            try {
                result = adapter(ctx);
            } catch (const CaseDrop&) {
                throw;
            } catch (const AdapterError& e) {
                adapter_error = e.msg;
            } catch (const std::exception& e) {
                threw = true;
                what = e.what();
            } catch (...) {
                threw = true;
                what = "an exception that is no std::exception";
            }
            printed = cap.text();
        }
        *twin_seen = ctx.twin_seen();
        const bool py_raised = c.result.rfind("!raise ", 0) == 0;
        const std::string got_result = threw ? "!raise (" + what + ")" : result.str();
        const bool result_ok = adapter_error.empty() && (py_raised ? threw : (!threw && got_result == c.result));
        // a state the codec refuses (the encoders throw) is a mismatch, shown as its error
        std::string got_world, got_args;
        try {
            got_world = world::encode_world(ctx.identity());
        } catch (const std::exception& e) {
            got_world = std::string("<the C++ world does not encode: ") + e.what() + ">";
        }
        try {
            got_args = ctx.encode_args().str();
        } catch (const std::exception& e) {
            got_args = std::string("<the C++ args do not encode: ") + e.what() + ">";
        }
        std::vector<Val> lines;
        for (auto& l : stdout_lines(printed)) lines.push_back(Val::str_(std::move(l)));
        const std::string got_stdout = Val::list(std::move(lines)).str();
        if (got_world != after) {               // the v22-only fields (world.hh) aren't compared: take AFTER's
            try {
                world::v22_only = world::v22_only_of(Val::parse(after));
                got_world = world::encode_world(ctx.identity());
            } catch (const std::exception&) {   // AFTER is no world, or C++'s doesn't encode: compared as it is
            }
        }
        const bool world_ok = got_world == after, args_ok = got_args == after_args, stdout_ok = got_stdout == c.stdout_text;
        if (result_ok && world_ok && args_ok && stdout_ok) return {Outcome::Match, ""};

        // a mismatch, unless C++ can't represent the AFTER side at all
        try {
            world::load_world(parse_blob(after, "AFTER"), ctx.identity());
        } catch (const std::exception& e) {
            throw CaseDrop{std::string("AFTER: ") + e.what()};
        }
        const std::string problem = ctx.after_args_problem(parse_blob(after_args, "AFTER args"));
        if (!problem.empty()) throw CaseDrop{"AFTER args: " + problem};

        std::ostringstream r;
        r << "  MISMATCH " << c.source << "\n";
        r << "    args: " << clip(args) << "\n";
        r << "    result: python " << clip(c.result) << " | c++ " << clip(got_result) << "\n";
        if (!adapter_error.empty()) r << "    adapter error: " << adapter_error << "\n";
        if (!world_ok) r << "    world: " << diff_text("", after, got_world) << "\n";
        if (!args_ok) r << "    args after: " << args_diff_text(after_args, got_args) << "\n";
        if (!stdout_ok) r << "    stdout: " << pair_text(c.stdout_text, got_stdout) << "\n";
        return {Outcome::Mismatch, r.str()};
    } catch (const CaseDrop& d) {
        return {Outcome::Drop, d.reason};
    } catch (const CaseError& e) {
        return {Outcome::Error, e.msg};
    } catch (const std::exception& e) {         // outside the adapter call: a runner fault, never a pass
        return {Outcome::Error, std::string("runner: ") + e.what()};
    } catch (const AdapterError& e) {            // outside the adapter call (CaseCtx construction): a runner fault
        return {Outcome::Error, "runner: " + e.msg};
    }
}

// A case whose adapter found a cached twin is run both ways (cached object, then a separate fresh copy), each
// from a clean reload of BEFORE; it passes if either interpretation fully matches. Else the first run's result.
Outcome run_case(const Case& c, const Adapter& adapter, const Options& o, const Retire* when)
{
    bool twin_seen = false;
    Outcome first = run_case_once(c, adapter, o, when, false, &twin_seen);
    if (first.kind == Outcome::Match || !twin_seen) return first;
    bool unused = false;
    const Outcome second = run_case_once(c, adapter, o, when, true, &unused);
    if (second.kind == Outcome::Match) return second;
    return first;
}

// qualname -> reason. Throws std::runtime_error if unreadable or a line has no reason.
std::map<std::string, std::string> read_no_cases(const std::string& path)
{
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot read " + path);
    std::map<std::string, std::string> out;
    std::string line;
    while (std::getline(in, line)) {
        const std::size_t b = line.find_first_not_of(" \t");
        if (b == std::string::npos || line[b] == '#') continue;
        const std::size_t sp = line.find(' ', b);
        const std::size_t r = sp == std::string::npos ? std::string::npos : line.find_first_not_of(' ', sp);
        if (r == std::string::npos) throw std::runtime_error(path + ": " + line + ": no reason given");
        out[line.substr(b, sp - b)] = line.substr(r);
    }
    return out;
}

// qualname -> its Retire; {} for path "". Lines: `<qualname> all <reason>`,
// `<qualname> <module>.<field>=<pyval> <reason>` or `<qualname> args~<text> <reason>`. Qualname `*` is the rule
// of every function without a line of its own (never with `all`). Throws std::runtime_error if unreadable, a line is
// malformed or has no reason, or a qualname is listed twice.
std::map<std::string, Retire> read_retired(const std::string& path)
{
    std::map<std::string, Retire> out;
    if (path.empty()) return out;
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot read " + path);
    std::string line;
    while (std::getline(in, line)) {
        std::istringstream words(line);
        std::string qn, which;
        if (!(words >> qn) || qn[0] == '#') continue;
        auto bad = [&](const std::string& why) { throw std::runtime_error(path + ": " + line + ": " + why); };
        Retire r;
        words >> which;
        std::getline(words >> std::ws, r.reason);
        if (r.reason.empty()) bad("no reason given");
        if (which == "all") {
            if (qn == "*") bad("`* all` would retire every case");
            r.all = true;
        } else if (which.rfind("args~", 0) == 0) {
            r.args_has = which.substr(5);
            if (r.args_has.empty()) bad("expected text after args~");
        } else {
            const std::size_t dot = which.find('.'), eq = which.find('=');
            if (dot == 0 || eq == std::string::npos || dot > eq || dot + 1 == eq || eq + 1 == which.size())
                bad("expected `all`, <module>.<field>=<value> or args~<text>");
            r.module = which.substr(0, dot);
            r.field = which.substr(dot + 1, eq - dot - 1);
            r.value = which.substr(eq + 1);
        }
        if (!out.emplace(qn, std::move(r)).second) bad("qualname listed twice");
    }
    return out;
}

bool has_prefix(const std::string& s, const std::string& p) { return s.compare(0, p.size(), p) == 0; }
bool selected(const Options& o, const std::string& qn) { return o.exact ? qn == o.prefix : has_prefix(qn, o.prefix); }

// qualname -> its .cases files over the roots (those with the prefix); notes a missing root
std::map<std::string, std::vector<fs::path>> case_files(const Options& o, std::ostream& out)
{
    std::map<std::string, std::vector<fs::path>> files;
    for (const auto& root : o.roots) {
        if (!fs::is_directory(root)) {
            out << "note: case root " << root << " does not exist\n";
            continue;
        }
        std::vector<fs::path> found;
        for (const auto& e : fs::directory_iterator(root))
            if (e.is_regular_file() && e.path().extension() == ".cases") found.push_back(e.path());
        std::sort(found.begin(), found.end());
        for (const auto& p : found) {
            const std::string qn = p.stem().string();
            if (selected(o, qn)) files[qn].push_back(p);
        }
    }
    return files;
}

}  // namespace

int run(const Options& o, const Registry& reg, std::ostream& out)
{
    std::map<std::string, std::string> no_cases;
    std::map<std::string, Retire> retired;
    try {
        no_cases = read_no_cases(o.no_cases);
        retired = read_retired(o.retired);
    } catch (const std::exception& e) {
        out << "error: " << e.what() << "\n";
        return 1;
    }
    const auto files = case_files(o, out);
    std::set<std::string> names;
    for (const auto& kv : reg)
        if (selected(o, kv.first)) names.insert(kv.first);
    for (const auto& kv : files) names.insert(kv.first);
    if (names.empty()) {
        out << "no registered function and no case file " << (o.exact ? "is" : "starts with") << " \"" << o.prefix
            << "\"\n";
        return 1;
    }

    const std::string saved = world::encode_world();
    bool fail = false;
    std::size_t n_fn = 0, n_total = 0, n_match = 0, n_mismatch = 0, n_drop = 0, n_retired = 0, n_no_adapter = 0,
                n_error = 0;
    for (const auto& qn : names) {
        const auto f = files.find(qn);
        std::vector<Case> all;
        try {
            if (f != files.end())
                for (const auto& p : f->second) {
                    auto cs = read_cases(p, qn);
                    all.insert(all.end(), std::make_move_iterator(cs.begin()), std::make_move_iterator(cs.end()));
                }
        } catch (const std::exception& e) {
            out << qn << ": case file error: " << e.what() << "\n";
            fail = true;
            continue;
        }
        auto rt = retired.find(qn);
        if (rt == retired.end()) rt = retired.find("*");     // the `*` line: every function without its own
        const Retire* when = rt != retired.end() ? &rt->second : nullptr;
        if (when != nullptr && when->all) {      // retired whole (a deleted function): nothing is read or run
            out << qn << ": " << all.size() << " cases retired (retired.txt: " << when->reason << ")\n";
            n_retired += all.size();
            continue;
        }
        const auto a = reg.find(qn);
        if (a == reg.end()) {
            const auto skip = no_cases.find(qn);
            if (skip != no_cases.end()) {        // listed in no_cases.txt: hand-tested, not replayable; never fails
                out << qn << ": skipped (no_cases.txt: " << skip->second << ")\n";
                continue;
            }
            out << qn << ": no adapter registered yet (" << all.size() << " cases)\n";
            ++n_no_adapter;
            if (o.strict && !all.empty()) fail = true;
            continue;
        }
        ++n_fn;
        const auto nc = no_cases.find(qn);
        if (all.empty()) {
            if (nc != no_cases.end()) {
                out << qn << ": 0 cases (no_cases.txt: " << nc->second << ")\n";
            } else {
                out << qn << ": 0 cases, not in no_cases.txt\n";
                fail = true;
            }
            continue;
        }
        std::size_t match = 0, drop = 0, retire = 0, pytest = 0, game = 0;
        std::string first_mismatch, first_drop, error;
        for (const auto& c : all) {
            ++(has_prefix(c.source, "game:") ? game : pytest);
            const Outcome r = run_case(c, a->second, o, when);
            if (r.kind == Outcome::Error) {
                error = c.source + ": " + r.detail;
                break;
            }
            if (r.kind == Outcome::Retired) {
                ++retire;
            } else if (r.kind == Outcome::Match) {
                ++match;
            } else if (r.kind == Outcome::Drop) {
                if (drop++ == 0) first_drop = c.source + ": " + r.detail;
            } else if (first_mismatch.empty()) {
                first_mismatch = r.detail;
            }
        }
        if (!error.empty()) {                    // a hard error: this function's counts mean nothing
            out << qn << ": case error: " << error << "\n";
            ++n_error;
            fail = true;
            continue;
        }
        const std::size_t run_n = all.size() - retire;   // the cases compared (or dropped)
        const std::size_t mismatch = run_n - match - drop;
        out << qn << ": " << match << "/" << run_n << " match, " << drop << " dropped";
        if (retire > 0) out << ", " << retire << " retired";
        out << " (" << pytest << "/" << game << ")\n";
        out << first_mismatch;
        if (drop > 0) out << "  first drop: " << first_drop << "\n";
        if (retire > 0) out << "  retired (retired.txt: " << when->reason << ")\n";
        if (match == 0 && run_n > 0) {           // nothing compared is never a pass, --strict or not
            out << "  FAIL: no case matched\n";
            fail = true;
        }
        if (nc != no_cases.end()) out << "  note: listed in no_cases.txt but has cases\n";
        n_total += run_n;
        n_match += match;
        n_mismatch += mismatch;
        n_drop += drop;
        n_retired += retire;
    }
    world::load_world(Val::parse(saved));
    out << "total: " << n_fn << " functions, " << n_match << "/" << n_total << " match, " << n_mismatch
        << " mismatched, " << n_drop << " dropped" << (o.strict ? " (strict)" : "") << ", " << n_retired
        << " retired, " << n_error
        << " with errors; " << n_no_adapter << " case files without an adapter\n";
    return (fail || n_mismatch > 0 || (o.strict && n_drop > 0)) ? 1 : 0;
}

int list(const Options& o, const Registry& reg, std::ostream& out)
{
    std::map<std::string, std::string> no_cases;
    try {
        no_cases = read_no_cases(o.no_cases);
    } catch (const std::exception& e) {
        out << "error: " << e.what() << "\n";
        return 1;
    }
    std::ostringstream notes;
    const auto files = case_files(o, notes);
    int code = 0;
    for (const auto& kv : reg) {
        if (!selected(o, kv.first)) continue;
        out << kv.first << "\t";
        try {
            std::size_t n = 0;
            const auto f = files.find(kv.first);
            if (f != files.end())
                for (const auto& p : f->second) n += read_cases(p, kv.first).size();
            out << n;
        } catch (const std::exception& e) {
            out << "error: " << e.what();
            code = 1;
        }
        const auto nc = no_cases.find(kv.first);
        if (nc != no_cases.end()) out << "\tno_cases: " << nc->second;
        out << "\n";
    }
    out << notes.str();
    return code;
}

int cli(int argc, char** argv)
{
    Options o;
    bool do_cases = false, do_list = false, roots_set = false, blobs_set = false;
    auto usage = [] {
        std::cerr << "usage: tests --cases <qualname-prefix> | --case <qualname> | --list [--cases-root DIR]... "
                     "[--blobs DIR]... [--strict]\n";
        return 2;
    };
    for (int i = 1; i < argc; ++i) {
        const std::string a = argv[i];
        const bool has_value = i + 1 < argc;
        if ((a == "--cases" || a == "--case") && has_value) {
            if (do_cases) return usage();        // one selector
            do_cases = true;
            o.exact = a == "--case";
            o.prefix = argv[++i];
        } else if (a == "--list") {
            do_list = true;
        } else if (a == "--cases-root" && has_value) {
            if (!roots_set) o.roots.clear();
            roots_set = true;
            o.roots.push_back(argv[++i]);
        } else if (a == "--blobs" && has_value) {
            if (!blobs_set) o.blobs.clear();
            blobs_set = true;
            o.blobs.push_back(argv[++i]);
        } else if (a == "--strict") {
            o.strict = true;
        } else {
            return usage();
        }
    }
    if (do_cases == do_list) return usage();
    return do_list ? list(o, registry(), std::cout) : run(o, registry(), std::cout);
}

}  // namespace cases
