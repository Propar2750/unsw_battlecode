// pyval: C++ side of the Python/C++ state encoding (spec §7.1); mirror of tools/cppport/pyval.py. Test-only.
// Grammar: N | T | F | int | f<repr> | "str" | [..] | (..) | (a,) | {k:v} | s{..} | @Type{f=v} | &name.
// parse() throws std::runtime_error with the offset on malformed input; str() reproduces the parsed text
// exactly (sets keep parsed order, they are not re-sorted).
#pragma once
#include <charconv>
#include <cstdint>
#include <cstdlib>
#include <stdexcept>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

class Val {
public:
    enum class Kind { None, Bool, Int, Float, Str, List, Tuple, Dict, Set, Obj, Ref };
    using DictItems = std::vector<std::pair<Val, Val>>;
    using Fields = std::vector<std::pair<std::string, Val>>;

    // ---- builders ----
    static Val none() { return Val(Kind::None); }
    static Val boolean(bool b) { Val v(Kind::Bool); v.b_ = b; return v; }
    static Val integer(int64_t x) { Val v(Kind::Int); v.text_ = std::to_string(x); return v; }
    static Val integer_u64(uint64_t x) { Val v(Kind::Int); v.text_ = std::to_string(x); return v; }
    static Val flt(std::string repr_text) { Val v(Kind::Float); v.text_ = std::move(repr_text); return v; }
    static Val str_(std::string s) { Val v(Kind::Str); v.text_ = std::move(s); return v; }
    static Val list(std::vector<Val> xs = {}) { Val v(Kind::List); v.items_ = std::move(xs); return v; }
    static Val tuple(std::vector<Val> xs = {}) { Val v(Kind::Tuple); v.items_ = std::move(xs); return v; }
    // set elements must already be in canonical (Python sorted) order
    static Val set(std::vector<Val> xs = {}) { Val v(Kind::Set); v.items_ = std::move(xs); return v; }
    static Val dict(DictItems kv = {}) { Val v(Kind::Dict); v.dict_ = std::move(kv); return v; }
    static Val obj(std::string type, Fields fields = {}) {
        Val v(Kind::Obj); v.text_ = std::move(type); v.fields_ = std::move(fields); return v;
    }
    static Val ref(std::string name) { Val v(Kind::Ref); v.text_ = std::move(name); return v; }

    // ---- parse / print ----
    static Val parse(std::string_view s) {
        Parser p{s, 0};
        Val v = p.value();
        if (p.i != s.size()) p.fail("trailing characters");
        return v;
    }
    std::string str() const { std::string out; write(out); return out; }

    // ---- accessors ----
    Kind kind() const { return kind_; }
    bool is_none() const { return kind_ == Kind::None; }
    bool as_bool() const { need(Kind::Bool); return b_; }
    int64_t as_int64() const {
        need(Kind::Int); int64_t x = 0;
        auto r = std::from_chars(text_.data(), text_.data() + text_.size(), x);
        if (r.ec != std::errc() || r.ptr != text_.data() + text_.size()) throw std::runtime_error("pyval: " + text_ + " does not fit int64");
        return x;
    }
    uint64_t as_u64() const {
        need(Kind::Int); uint64_t x = 0;
        auto r = std::from_chars(text_.data(), text_.data() + text_.size(), x);
        if (r.ec != std::errc() || r.ptr != text_.data() + text_.size()) throw std::runtime_error("pyval: " + text_ + " does not fit uint64");
        return x;
    }
    int as_int() const {
        int64_t x = as_int64();
        if (x < INT32_MIN || x > INT32_MAX) throw std::runtime_error("pyval: " + text_ + " does not fit int");
        return static_cast<int>(x);
    }
    double as_double() const { need(Kind::Float); return std::strtod(text_.c_str(), nullptr); }
    const std::string& as_str() const { need(Kind::Str); return text_; }
    const std::vector<Val>& items() const {
        if (kind_ != Kind::List && kind_ != Kind::Tuple && kind_ != Kind::Set) throw std::runtime_error("pyval: not a sequence");
        return items_;
    }
    const DictItems& dict_items() const { need(Kind::Dict); return dict_; }
    const std::string& obj_type() const { need(Kind::Obj); return text_; }
    const Fields& fields() const { need(Kind::Obj); return fields_; }
    const Val& field(const std::string& name) const {
        need(Kind::Obj);
        for (auto& f : fields_) if (f.first == name) return f.second;
        throw std::runtime_error("pyval: no field " + name + " in " + text_);
    }
    const std::string& ref_name() const { need(Kind::Ref); return text_; }

private:
    explicit Val(Kind k) : kind_(k) {}
    void need(Kind k) const { if (kind_ != k) throw std::runtime_error("pyval: wrong kind"); }

    Kind kind_;
    bool b_ = false;
    std::string text_;           // Int/Float: text; Str: unescaped; Obj: type; Ref: name
    std::vector<Val> items_;     // List/Tuple/Set
    DictItems dict_;
    Fields fields_;

    void write(std::string& o) const {
        switch (kind_) {
            case Kind::None: o += 'N'; break;
            case Kind::Bool: o += b_ ? 'T' : 'F'; break;
            case Kind::Int: o += text_; break;
            case Kind::Float: o += 'f'; o += text_; break;
            case Kind::Str:
                o += '"';
                for (char c : text_) {
                    if (c == '\\') o += "\\\\"; else if (c == '"') o += "\\\""; else if (c == '\n') o += "\\n"; else if (c == '\r') o += "\\r"; else o += c;
                }
                o += '"'; break;
            case Kind::List: seq(o, "[", "]"); break;
            case Kind::Set: seq(o, "s{", "}"); break;
            case Kind::Tuple: seq(o, "(", items_.size() == 1 ? ",)" : ")"); break;
            case Kind::Dict:
                o += '{';
                for (size_t i = 0; i < dict_.size(); ++i) {
                    if (i) o += ',';
                    dict_[i].first.write(o); o += ':'; dict_[i].second.write(o);
                }
                o += '}'; break;
            case Kind::Obj:
                o += '@'; o += text_; o += '{';
                for (size_t i = 0; i < fields_.size(); ++i) {
                    if (i) o += ',';
                    o += fields_[i].first; o += '='; fields_[i].second.write(o);
                }
                o += '}'; break;
            case Kind::Ref: o += '&'; o += text_; break;
        }
    }
    void seq(std::string& o, const char* open, const char* close) const {
        o += open;
        for (size_t i = 0; i < items_.size(); ++i) { if (i) o += ','; items_[i].write(o); }
        o += close;
    }

    struct Parser {
        std::string_view s;
        size_t i;
        [[noreturn]] void fail(const std::string& msg) const {
            throw std::runtime_error("pyval: " + msg + " at offset " + std::to_string(i));
        }
        char peek() const { return i < s.size() ? s[i] : '\0'; }
        bool at_end() const { return i >= s.size(); }
        void eat(char c) { if (at_end() || s[i] != c) fail(std::string("expected '") + c + "'"); ++i; }
        static bool name_char(char c) {
            return (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || c == '_' || c == '.';
        }
        std::string name() {
            size_t st = i;
            while (!at_end() && name_char(s[i])) ++i;
            if (i == st) fail("expected name");
            return std::string(s.substr(st, i - st));
        }
        // after the opening bracket: parse items until close; returns true if a trailing comma was seen
        template <class F> bool seq(char close, F item) {
            if (peek() == close && !at_end()) { ++i; return false; }
            while (true) {
                item();
                if (at_end()) fail(std::string("expected ',' or '") + close + "'");
                if (s[i] == ',') {
                    ++i;
                    if (!at_end() && s[i] == close) { ++i; return true; }
                } else if (s[i] == close) { ++i; return false; }
                else fail(std::string("expected ',' or '") + close + "'");
            }
        }
        Val value() {
            if (at_end()) fail("unexpected end");
            char c = s[i];
            switch (c) {
                case 'N': ++i; return none();
                case 'T': ++i; return boolean(true);
                case 'F': ++i; return boolean(false);
                case 'f': {
                    ++i; size_t st = i;
                    while (!at_end() && (name_char(s[i]) || s[i] == '+' || s[i] == '-')) ++i;
                    if (i == st) fail("bad float");
                    return flt(std::string(s.substr(st, i - st)));
                }
                case '"': return string();
                case '[': { ++i; Val v = list(); if (seq(']', [&] { v.items_.push_back(value()); })) fail("trailing comma in list"); return v; }
                case '(': {
                    ++i; Val v = tuple();
                    bool tr = seq(')', [&] { v.items_.push_back(value()); });
                    if (tr != (v.items_.size() == 1)) fail("bad tuple comma");
                    return v;
                }
                case '{': {
                    ++i; Val v = dict();
                    if (seq('}', [&] { Val k = value(); eat(':'); Val x = value(); v.dict_.emplace_back(std::move(k), std::move(x)); }))
                        fail("trailing comma in dict");
                    return v;
                }
                case 's': {
                    ++i; eat('{'); Val v = set();
                    if (seq('}', [&] { v.items_.push_back(value()); })) fail("trailing comma in set");
                    return v;
                }
                case '@': {
                    ++i; Val v = obj(name()); eat('{');
                    if (seq('}', [&] { std::string n = name(); eat('='); v.fields_.emplace_back(std::move(n), value()); }))
                        fail("trailing comma in object");
                    return v;
                }
                case '&': ++i; return ref(name());
                default: break;
            }
            if (c == '-' || (c >= '0' && c <= '9')) return integer_text();
            fail("unexpected character");
        }
        Val integer_text() {
            size_t st = i;
            if (s[i] == '-') ++i;
            if (at_end() || s[i] < '0' || s[i] > '9') fail("bad integer");
            if (s[i] == '0') {
                if (i != st) fail("bad integer");   // "-0"
                ++i;
            } else {
                while (!at_end() && s[i] >= '0' && s[i] <= '9') ++i;
            }
            Val v(Kind::Int); v.text_ = std::string(s.substr(st, i - st)); return v;
        }
        Val string() {
            eat('"'); std::string out;
            while (true) {
                if (at_end()) fail("unterminated string");
                char c = s[i++];
                if (c == '"') return str_(std::move(out));
                if (c == '\\') {
                    if (at_end()) fail("unterminated string");
                    char e = s[i++];
                    if (e == 'n') out += '\n'; else if (e == 'r') out += '\r'; else if (e == '"' || e == '\\') out += e; else { --i; fail("bad escape"); }
                } else out += c;
            }
        }
    };
};
