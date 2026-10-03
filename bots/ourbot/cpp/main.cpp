#include "helper.hpp"
#include "config.hpp"

int main()
{
    config::init();
    auto [ct, game] = unswbc::init();
    while (unswbc::update(ct, game))
    {
        ct.make_move(unswbc::Direction::NORTH);
        unswbc::end_turn();
    }
}
