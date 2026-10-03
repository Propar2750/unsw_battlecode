#include "helper.hpp"

int main()
{
    auto [ct, game] = unswbc::init();
    while (unswbc::update(ct, game))
    {
        ct.make_move(unswbc::Direction::NORTH);
        unswbc::end_turn();
    }
}
