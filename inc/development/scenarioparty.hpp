#pragma once

#include "magic/enum.hpp"
#include <functional>

namespace Json { class Value; }

namespace Sorcery {
struct Context;
class Character;
class Game;

struct ScenarioCharacter {
		static auto refresh(Character &hero) -> void;
		static auto teach(Character &hero, Enums::Magic::SpellID spell) -> void;
};

// Load a complete roster into a new, disposable game.
auto prepare_scenario_party(Context &ctx, Game &game, const Json::Value &scenario,
							const std::function<void()> &start_empty_game = {}) -> void;
}
