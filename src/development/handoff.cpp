#include "development/handoff.hpp"
#include "core/testseed.hpp"
#include "engine/define.hpp"
#include "game/game.hpp"
#include "types/character/magic.hpp"
#include "types/meta.hpp"
#include "types/state.hpp"
#include "types/world/explore.hpp"
#include "types/world/level.hpp"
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

static auto snapshot(const Game &game) -> Json::Value {
	const auto &state{*game.state};
	auto result{location(state)};
	result["revision"] = SORCERY_HANDOFF_REVISION;
	result["scenario_version"] = scenario_version;
	result["seed"] = test_seed().value();
	result["effects"]["light_turns"] = state.get_lit_turns();
	result["effects"]["maporfic"] = state.get_maporifc();
	result["effects"]["latumapic"] = state.get_latumapic();
	result["room_count"] = static_cast<Json::UInt64>(state.level->room_count());
	result["occupied"] = Json::arrayValue;
	for (auto id : state.seeded_room_encounters())
		result["occupied"].append(static_cast<Json::UInt64>(id));
	for (const auto &[depth, explored] : state.explored) {
		auto &tiles{result["explored"][std::to_string(depth)]};
		tiles = Json::arrayValue;
		for (int y{0}; y < 20; ++y)
			for (int x{0}; x < 20; ++x)
				if (explored.at(x, y)) {
					Json::Value tile;
					tile.append(x);
					tile.append(y);
					tiles.append(tile);
				}
	}
	result["party"] = Json::arrayValue;
	for (const auto id : state.get_party_characters()) {
		const auto &hero{game.characters.at(id)};
		result["party"].append(member(id, hero));
		for (const auto &item : hero.inventory.items()) {
			Json::Value detail;
			detail["name"] = item.get_display_name();
			detail["regeneration"] = item.get_regen();
			result["item_details"][std::to_string(id)].append(detail);
		}
	}
	return result;
}

auto captured(const Game &game) -> void {
	if (enabled())
		emit("CAPTURE", snapshot(game));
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
	auto result{snapshot(game)};
	result["elapsed_ms"] = static_cast<Json::Int64>(elapsed.count());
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
