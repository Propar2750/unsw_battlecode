// Golden-case adapters for selfbody.py (spec docs/specs/cpp-port/selfbody.md).
#include "cases.hpp"
#include "selfbody.hpp"

using selfbody::SelfBody;

REGISTER("selfbody.SelfBody.__init__", [](cases::CaseCtx& c) -> Val {
    c.init_self(SelfBody());
    return Val::none();
});

REGISTER("selfbody.SelfBody.head", [](cases::CaseCtx& c) -> Val {
    return Val::integer(c.arg<SelfBody>(0).head());
});

REGISTER("selfbody.SelfBody.tail", [](cases::CaseCtx& c) -> Val {
    return Val::integer(c.arg<SelfBody>(0).tail());
});

REGISTER("selfbody.SelfBody.known", [](cases::CaseCtx& c) -> Val {
    return Val::integer(c.arg<SelfBody>(0).known());
});

REGISTER("selfbody.SelfBody.predict", [](cases::CaseCtx& c) -> Val {
    c.arg<SelfBody>(0).predict(c.arg<unswbc::Controller>(1), c.arg<mapping::Map>(2));
    return Val::none();
});

REGISTER("selfbody.SelfBody.update", [](cases::CaseCtx& c) -> Val {
    c.arg<SelfBody>(0).update(c.arg<unswbc::Controller>(1), c.arg<mapping::Map>(2));
    return Val::none();
});
