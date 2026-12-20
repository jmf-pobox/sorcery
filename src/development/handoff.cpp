#include "development/handoff.hpp"
#ifdef SORCERY_GUI_PROBES
#include "core/testseed.hpp"
#endif
#include "engine/define.hpp"
#include "expedition_revision.hpp"
#include "game/game.hpp"
#include "types/character/magic.hpp"
#include "types/meta.hpp"
#include "types/state.hpp"
#include <chrono>
#include <cstdlib>
#include <format>
#include <iostream>
#include <json/writer.h>
#include <map>
#include <string>
#include <string_view>
#include <utility>

namespace Sorcery::Handoff {
namespace {
	using Clock = std::chrono::steady_clock;
	Clock::time_point launch_time;
	Json::Value scenario_version;

	auto enabled() -> bool {
		const auto *flag{std::getenv("SORCERY_HANDOFF")};
		return flag && std::string_view{flag} == "1" && std::getenv("SORCERY_TEST_SESSION");
	}

	auto location(const State &state) -> Json::Value {
		const auto position{state.get_player_pos()};
		Json::Value result;
		result["format"] = 1;
		result["turn"] = state.get_turns();
		result["depth"] = state.get_depth();
		result["x"] = position.x;
		result["y"] = position.y;
		result["facing"] = std::string{enum_name(state.get_player_facing())};
		return result;
	}

	auto emit(std::string_view event, const Json::Value &result) -> void {
		Json::StreamWriterBuilder writer;
		writer["indentation"] = "";
		std::cerr << event << ' ' << Json::writeString(writer, result) << '\n';
	}

	auto action_name(int movement) -> const char * {
		switch (movement) {
		case MOVE_FORWARD:
			return "forward";
		case MOVE_BACKWARD:
			return "backward";
		case MOVE_TURN_LEFT:
			return "left";
		case MOVE_TURN_RIGHT:
			return "right";
		case MOVE_TURN_AROUND:
			return "around";
		default:
			return "unknown";
		}
	}

	auto points(const std::map<unsigned int, unsigned int> &slots) -> Json::Value {
		Json::Value values{Json::arrayValue};
		for (unsigned int level{1}; level <= 7; ++level)
			values.append(slots.at(level));
		return values;
	}

	auto inventory(const Inventory &pack) -> Json::Value {
		Json::Value items{Json::arrayValue};
		for (const auto &item : pack.items()) {
			Json::Value entry;
			entry["type"] = std::string{enum_name(item.get_type_id())};
			entry["known"] = item.get_known();
			entry["equipped"] = item.get_equipped();
			entry["cursed"] = item.get_cursed();
			entry["usable"] = item.get_usable();
			items.append(entry);
		}
		return items;
	}

	auto member(unsigned int id, const Character &hero) -> Json::Value {
		Json::Value result;
		result["id"] = id;
		result["name"] = hero.get_name();
		result["class"] = std::string{enum_name(hero.get_class())};
		result["race"] = std::string{enum_name(hero.get_race())};
		result["alignment"] = std::string{enum_name(hero.get_alignment())};
		result["level"] = hero.get_level();
		result["status"] = std::string{enum_name(hero.get_status())};
		result["hp"] = hero.get_current_hp();
		result["max_hp"] = hero.get_max_hp();
		result["gold"] = hero.get_gold();
		for (const auto &[attribute, score] : hero.get_cur_attr())
			result["attributes"][std::string{enum_name(attribute)}] = score;
		using enum Enums::Character::Ability;
		auto &derived{result["derived"]};
		const auto &scores{hero.abilities()};
		derived["ATTACK_MODIFIER"] = scores.at(ATTACK_MODIFIER);
		derived["BONUS_DAMAGE"] = scores.at(BONUS_DAMAGE);
		derived["UNARMED_DAMAGE"] = scores.at(UNARMED_DAMAGE);
		derived["MAGE_SPELL_LEARN"] = scores.at(MAGE_SPELL_LEARN);
		derived["PRIEST_SPELL_LEARN"] = scores.at(PRIEST_SPELL_LEARN);
		derived["IDENTIFY_FOES"] = scores.at(IDENTIFY_FOES);
		derived["VITALITY_BONUS"] = scores.at(VITALITY_BONUS);
		derived["BONUS_HIT_POINTS"] = scores.at(BONUS_HIT_POINTS);
		derived["DEAD_RESURRECT"] = scores.at(DEAD_RESURRECT);
		derived["ASHES_RESURRECT"] = scores.at(ASHES_RESURRECT);
		derived["DI_KADORTO_RESURRECT"] = scores.at(DI_KADORTO_RESURRECT);
		derived["INITIATIVE_MODIFIER"] = scores.at(INITIATIVE_MODIFIER);
		derived["IDENTIFY_TRAP"] = scores.at(IDENTIFY_TRAP);
		derived["ACTIVATE_TRAP"] = scores.at(ACTIVATE_TRAP);
		derived["BASE_AVOID_PIT"] = scores.at(BASE_AVOID_PIT);
		derived["BASE_RESIST_BONUS"] = scores.at(BASE_RESIST_BONUS);
		derived["EQUIPMENT_INTACT_ON_WIPE"] = scores.at(EQUIPMENT_INTACT_ON_WIPE);
		derived["RESISTANCE_VS_POISON_PARALYSIS"] = scores.at(RESISTANCE_VS_POISON_PARALYSIS);
		derived["RESISTANCE_VS_CRITICAL_HIT"] = scores.at(RESISTANCE_VS_CRITICAL_HIT);
		derived["RESISTANCE_VS_STONING"] = scores.at(RESISTANCE_VS_STONING);
		derived["RESISTANCE_VS_BREATH_ATTACKS"] = scores.at(RESISTANCE_VS_BREATH_ATTACKS);
		derived["RESISTANCE_VS_POISON_GAS_TRAP"] = scores.at(RESISTANCE_VS_POISON_GAS_TRAP);
		derived["RESISTANCE_VS_MAGE_PRIEST_TRAP"] = scores.at(RESISTANCE_VS_MAGE_PRIEST_TRAP);
		derived["RESISTANCE_VS_SILENCE"] = scores.at(RESISTANCE_VS_SILENCE);
		result["inventory"] = inventory(hero.inventory);
		const auto magic{hero.magic()};
		result["arcane"] = points(magic.mage_current_spellpoints());
		result["divine"] = points(magic.priest_current_spellpoints());
		result["known_spells"] = Json::arrayValue;
		for (const auto &spell : magic.get_spells())
			if (spell.known)
				result["known_spells"].append(std::string{enum_name(spell.id)});
		return result;
	}
}

auto start_clock() -> void {
	launch_time = Clock::now();
}

auto set_version(unsigned int version) -> void {
	scenario_version = version;
}

auto clear_scenario() -> void {
	scenario_version = Json::nullValue;
}

auto expedition_ready(const Game &game) -> void {
	if (!std::getenv("SORCERY_TEST_SESSION"))
		return;
	const auto &state{*game.state};
	const auto position{state.get_player_pos()};
	std::cerr << std::format("EXPEDITION_READY depth={} x={} y={} facing={} party={}\n", state.get_depth(), position.x,
							 position.y, std::to_underlying(state.get_player_facing()), state.get_party_size());
	if (!enabled())
		return;
	const auto elapsed{std::chrono::duration_cast<std::chrono::milliseconds>(Clock::now() - launch_time)};
	auto result{location(state)};
	result["revision"] = SORCERY_HANDOFF_REVISION;
	// Quickstart has no scenario version. Never infer one from a file beside the executable.
	result["scenario_version"] = scenario_version;
	result["elapsed_ms"] = static_cast<Json::Int64>(elapsed.count());
#ifdef SORCERY_GUI_PROBES
	result["seed"] = test_seed().value();
#else
	result["seed"] = Json::nullValue;
#endif
	result["effects"]["light_turns"] = state.get_lit_turns();
	result["effects"]["maporfic"] = state.get_maporifc();
	result["effects"]["latumapic"] = state.get_latumapic();
	result["party"] = Json::arrayValue;
	for (const auto id : state.get_party_characters())
		result["party"].append(member(id, game.characters.at(id)));
	emit("HANDOFF", result);
}

auto movement_completed(const Game &game, int movement, bool moved) -> void {
	if (!enabled())
		return;
	auto result{location(*game.state)};
	result["action"] = action_name(movement);
	result["moved"] = moved;
	emit("MOVEMENT", result);
}
}
