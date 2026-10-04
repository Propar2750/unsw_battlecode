// Python str()/repr() for the values the bot prints in LOG lines (spec §5). DEBUG only on the judge.
#pragma once
#include "helper.hpp"
#include <cstdio>
#include <string>
#include <vector>

inline std::string py_str(int v) { return std::to_string(v); }
inline std::string py_str(bool v) { return v ? "True" : "False"; }
inline std::string py_str(const std::string& s) { return s; }
inline std::string py_str(const char* s) { return s; }
inline std::string py_str(const std::vector<int>& v)
{
    std::string s = "[";
    for (std::size_t i = 0; i < v.size(); ++i) { if (i) s += ", "; s += std::to_string(v[i]); }
    return s + "]";
}
template <class... T> std::string py_tuple(const T&... xs)
{
    std::vector<std::string> parts{py_str(xs)...};
    std::string s = "(";
    for (std::size_t i = 0; i < parts.size(); ++i) { if (i) s += ", "; s += parts[i]; }
    if (parts.size() == 1) s += ",";
    return s + ")";
}
inline std::string py_none() { return "None"; }
inline std::string py_fixed3(double x) { char b[64]; std::snprintf(b, sizeof b, "%.3f", x); return b; }
inline std::string py_dir_repr(unswbc::Direction d)
{
    switch (d.value) {
        case 'N': return "<Direction.NORTH: 'N'>";
        case 'E': return "<Direction.EAST: 'E'>";
        case 'S': return "<Direction.SOUTH: 'S'>";
        default: return "<Direction.WEST: 'W'>";
    }
}
// repr of a list of Directions: [<Direction.NORTH: 'N'>, ...]
inline std::string py_dirs_repr(const std::vector<unswbc::Direction>& ds)
{
    std::string s = "[";
    for (std::size_t i = 0; i < ds.size(); ++i) { if (i) s += ", "; s += py_dir_repr(ds[i]); }
    return s + "]";
}
// print("LOG", *parts): space-joined, one line.
inline void log_line(unswbc::Controller&, std::initializer_list<std::string> parts)
{
    std::string s = "LOG";
    for (auto& p : parts) { s += ' '; s += p; }
    std::cout << s << '\n';
}
