#include "check.hpp"
#include "pyfmt.hpp"

TEST(pyfmt_matches_python_str) {
    CHECK_EQ(py_str(true), std::string("True"));
    CHECK_EQ(py_str(false), std::string("False"));
    CHECK_EQ(py_str(-3), std::string("-3"));
    CHECK_EQ(py_str(std::vector<int>{}), std::string("[]"));
    CHECK_EQ(py_str(std::vector<int>{0, 2}), std::string("[0, 2]"));
    CHECK_EQ(py_tuple(1, 5, 0, 1), std::string("(1, 5, 0, 1)"));
    CHECK_EQ(py_tuple(3), std::string("(3,)"));
    CHECK_EQ(py_none(), std::string("None"));
    CHECK_EQ(py_fixed3(0.5), std::string("0.500"));
    CHECK_EQ(py_fixed3(2.0 / 3.0), std::string("0.667"));
    CHECK_EQ(py_fixed3(0.0005), std::string("0.001"));   // Python: f"{0.0005:.3f}" == '0.001' (binary value is above .0005)
    CHECK_EQ(py_dir_repr(unswbc::Direction::NORTH), std::string("<Direction.NORTH: 'N'>"));
}
