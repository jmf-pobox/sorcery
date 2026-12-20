#pragma once

namespace Json { class Value; }

namespace Sorcery {
class Character;
struct Context;

// Resolve the equipment and spells against the game's catalogs.
auto prepare_scenario_loadout(const Context &ctx, Character &hero, const Json::Value &row) -> void;
}
