#pragma once
#include <string>

namespace config {
bool _debug_enabled(const std::string& start_dir);
extern bool DEBUG;
void init();
}
