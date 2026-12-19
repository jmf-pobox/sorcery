#pragma once

#include <functional>

namespace Json { class Value; }

namespace Sorcery {
struct Context;
class Game;

// Load a complete roster into a new, disposable game.
auto prepare_scenario_party(Context &ctx, Game &game, const Json::Value &scenario,
							const std::function<void()> &start_empty_game = {}) -> void;
}
