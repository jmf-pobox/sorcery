#pragma once

namespace Json { class Value; }

namespace Sorcery {
struct Context;
class Game;

// Load a complete roster only into a new, disposable game.
auto prepare_scenario_party(Context &ctx, Game &game, const Json::Value &scenario) -> void;
}
