// Golden-case adapters for communication.py (spec docs/specs/cpp-port/communication.md).
#include "cases.hpp"
#include "communication.hpp"
#include <stdexcept>

namespace {

// A Python int word as recorded: may be negative (decode(-1)) or up to 2^64-1. Kept as its text.
struct Word {
    std::string text;
    bool negative() const { return !text.empty() && text[0] == '-'; }
    std::uint64_t u64() const { return Val::parse(text).as_u64(); }
};

// _seal's fields argument: a list or a tuple of (value, bits) pairs (Python accepts either; kept to round-trip).
struct SealFields {
    bool is_tuple = false;
    std::vector<std::pair<std::int64_t, int>> fields;
};

}  // namespace

namespace cases {
template <> struct ArgCodec<SealFields> {
    static SealFields dec(const Val& v, CaseCtx&)
    {
        if (v.kind() != Val::Kind::List && v.kind() != Val::Kind::Tuple) throw std::runtime_error("expected a list or tuple");
        SealFields f;
        f.is_tuple = v.kind() == Val::Kind::Tuple;
        for (const Val& p : v.items()) {
            if (p.kind() != Val::Kind::Tuple || p.items().size() != 2) throw std::runtime_error("expected a (value, bits) pair");
            f.fields.push_back({p.items()[0].as_int64(), p.items()[1].as_int()});
        }
        return f;
    }
    static Val enc(const SealFields& f, const world::Args&)
    {
        std::vector<Val> out;
        for (const auto& p : f.fields) out.push_back(Val::tuple({Val::integer(p.first), Val::integer(p.second)}));
        return f.is_tuple ? Val::tuple(out) : Val::list(out);
    }
};
template <> struct ArgCodec<Word> {
    static Word dec(const Val& v, CaseCtx&)
    {
        if (v.kind() != Val::Kind::Int) throw std::runtime_error("expected an int");
        return Word{v.str()};
    }
    static Val enc(const Word& w, const world::Args&) { return Val::parse(w.text); }
};
}  // namespace cases

namespace {

Val u64(std::uint64_t w) { return Val::integer_u64(w); }

Val ints(std::initializer_list<int> xs)
{
    std::vector<Val> out;
    for (int x : xs) out.push_back(Val::integer(x));
    return Val::tuple(out);
}

Val enc_decoded(const communication::Decoded& d)
{
    using namespace communication;
    auto pairs = [](const std::vector<std::pair<int, int>>& xys) {
        std::vector<Val> out;
        for (const auto& p : xys) out.push_back(ints({p.first, p.second}));
        return Val::list(out);
    };
    switch (d.index() + 1) {
        case TYPE_QUEEN_POS: { auto& m = std::get<QueenPosMsg>(d); return ints({1, m.x, m.y, m.r4}); }
        case TYPE_ENEMIES: {
            auto& m = std::get<EnemiesMsg>(d);
            return Val::tuple({Val::integer(2), pairs(m.xys), Val::integer(m.r4), Val::integer(m.qx), Val::integer(m.qy),
                               Val::integer(m.qr4)});
        }
        case TYPE_STATUS: { auto& m = std::get<StatusMsg>(d); return ints({3, m.x, m.y, m.length}); }
        case TYPE_DISTRESS: {
            auto& m = std::get<DistressMsg>(d);
            std::vector<Val> ids;
            for (int i : m.ids) ids.push_back(Val::integer(i));
            return Val::tuple({Val::integer(4), Val::list(ids)});
        }
        case TYPE_PEARL_CLAIM: { auto& m = std::get<PearlClaimMsg>(d); return ints({5, m.x, m.y}); }
        case TYPE_QUEEN_CLAIM: { auto& m = std::get<QueenClaimMsg>(d); return ints({6, m.qx, m.qy, m.qr4, m.cx, m.cy}); }
        default: { auto& m = std::get<PortalProbeMsg>(d); return ints({7, m.x, m.y, m.length, m.stuck, m.intent}); }
    }
}

std::vector<std::pair<int, int>> xy_list(const std::vector<std::tuple<int, int>>& in)
{
    std::vector<std::pair<int, int>> out;
    for (const auto& t : in) out.emplace_back(std::get<0>(t), std::get<1>(t));
    return out;
}

}  // namespace

REGISTER("communication.checksum", [](cases::CaseCtx& c) -> Val {
    const Word& w = c.arg<Word>(0);
    if (w.negative()) throw std::runtime_error("negative word");
    return Val::integer(communication::checksum(w.u64()));
});

REGISTER("communication._seal", [](cases::CaseCtx& c) -> Val {
    return u64(communication::_seal(c.int_arg(0), c.arg<SealFields>(1).fields));
});

REGISTER("communication.encode_queen", [](cases::CaseCtx& c) -> Val {
    return u64(communication::encode_queen(c.int_arg(0), c.int_arg(1), c.int_arg(2)));
});

REGISTER("communication.encode_enemies", [](cases::CaseCtx& c) -> Val {
    return u64(communication::encode_enemies(xy_list(c.arg<std::vector<std::tuple<int, int>>>(0)), c.int_arg(1),
                                             c.int_arg(2), c.int_arg(3), c.int_arg(4)));
});

REGISTER("communication.encode_status", [](cases::CaseCtx& c) -> Val {
    return u64(communication::encode_status(c.int_arg(0), c.int_arg(1), c.int_arg(2)));
});

REGISTER("communication.encode_distress", [](cases::CaseCtx& c) -> Val {
    return u64(communication::encode_distress(c.arg<std::vector<int>>(0)));
});

REGISTER("communication.encode_claim", [](cases::CaseCtx& c) -> Val {
    return u64(communication::encode_claim(c.int_arg(0), c.int_arg(1)));
});

REGISTER("communication.encode_queen_claim", [](cases::CaseCtx& c) -> Val {
    return u64(communication::encode_queen_claim(c.int_arg(0), c.int_arg(1), c.int_arg(2), c.int_arg(3), c.int_arg(4)));
});

REGISTER("communication.encode_probe", [](cases::CaseCtx& c) -> Val {
    return u64(communication::encode_probe(c.int_arg(0), c.int_arg(1), c.int_arg(2), c.int_arg(3), c.int_arg(4)));
});

REGISTER("communication.decode", [](cases::CaseCtx& c) -> Val {
    const Word& w = c.arg<Word>(0);
    if (w.negative()) return Val::none();                 // Python: word < 0 -> None (a uint64 cannot be negative)
    auto d = communication::decode(w.u64());
    return d ? enc_decoded(*d) : Val::none();
});

REGISTER("communication.send_all", [](cases::CaseCtx& c) -> Val {
    communication::send_all(c.arg<unswbc::Controller>(0), c.arg<Word>(1).u64());
    return Val::none();
});

REGISTER("communication.should_suicide", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(communication::should_suicide(c.arg<std::vector<std::tuple<int, int, int>>>(0), c.int_arg(1),
                                                      c.int_arg(2), c.int_arg(3), c.int_arg(4), c.int_arg(5)));
});

REGISTER("communication.MergeTarget.__init__", [](cases::CaseCtx& c) -> Val {
    c.init_self(communication::MergeTarget());
    return Val::none();
});

REGISTER("communication.MergeTarget.hear", [](cases::CaseCtx& c) -> Val {
    c.arg<communication::MergeTarget>(0).hear(c.arg<std::vector<std::tuple<int, int, int>>>(1), c.int_arg(2), c.int_arg(3));
    return Val::none();
});

REGISTER("communication.MergeTarget.get", [](cases::CaseCtx& c) -> Val {
    auto r = c.arg<communication::MergeTarget>(0).get(c.int_arg(1), c.int_arg(2));
    return r ? ints({r->first, r->second}) : Val::none();
});
