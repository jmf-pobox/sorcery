#pragma once

#include <functional>

namespace Sorcery {
struct Context;

namespace Development { auto start_expedition(Context &ctx, const std::function<void()> &start_empty_game) -> bool; }
}
