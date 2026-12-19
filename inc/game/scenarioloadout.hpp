#pragma once

namespace Json { class Value; }

namespace Sorcery {
class Character;
struct Context;

auto prepare_scenario_loadout(const Context &ctx, Character &hero, const Json::Value &row) -> void;
}
