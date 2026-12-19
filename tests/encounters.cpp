#include "core/context.hpp"
#include "core/random.hpp"
#include "core/resources.hpp"
#include "game/game.hpp"
#include "resources/encounterstore.hpp"
#include "resources/levelstore.hpp"
#include "resources/monsterstore.hpp"
#include "test_assert.hpp"
#include "types/dice.hpp"
#include "types/monster/encountergenerator.hpp"
#include "types/monster/monstergroup.hpp"
#include "types/state.hpp"
#include "types/world/level.hpp"
#include "types/world/tile.hpp"
#include <algorithm>
#include <iostream>
#include <set>

namespace Sorcery::Test {
namespace {
	auto check_plain_square(const Level &level, Coordinate square) -> void {
		using enum Enums::Tile::Properties;
		const auto &tile{level.at(square)};
		require(!tile.is(ROCK) && !tile.is(DARKNESS) && !tile.is(ANTIMAGIC), "Unsafe starting terrain");
		require(!level.is_room(square) && !tile.has_event().has_value(), "Start has a room encounter or event");
		require(!tile.has_stairs().has_value() && !tile.has_chute().has_value() && !tile.has_teleport().has_value() &&
					!tile.has_elevator().has_value(),
				"Start changes floor or position");
		using enum Enums::Tile::Features;
		for (const auto feature : {PIT, SPINNER, POOL, FOUNTAIN, MESSAGE, MOVEMENT_NORTH, MOVEMENT_SOUTH, MOVEMENT_EAST,
								   MOVEMENT_WEST, PORTAL, NOTICE})
			require(!tile.has(feature), "Start has an interactive map feature");
	}

	auto check_starting_route(const Level &level, Coordinate start, Enums::Map::Direction blocked) -> void {
		using enum Enums::Map::Direction;
		using enum Enums::Tile::Edge;
		const bool vertical{blocked == EAST || blocked == WEST};
		const auto outward{vertical ? NORTH : EAST};
		const auto inward{vertical ? SOUTH : WEST};
		const Coordinate destination{vertical ? start.x : start.x + 1, vertical ? start.y + 1 : start.y};
		check_plain_square(level, start);
		check_plain_square(level, destination);
		const auto &tile{level.at(start)};
		require(tile.wall(outward) == NO_EDGE && tile.walkable(outward), "Outward step is blocked");
		const auto &back{level.at(destination)};
		require(back.wall(inward) == NO_EDGE && back.walkable(inward), "Return step is blocked");
		require(tile.wall(blocked) == WALL && !tile.walkable(blocked), "Expected a solid wall at the start");
	}

	auto check_rooms(State &state, Random &random) -> void {
		const auto &level = *state.level;
		const auto first = level.wrap_bottom_left();
		const auto last = level.wrap_top_right();
		std::set<std::size_t> rooms;
		for (int y = first.y; y <= last.y; ++y) {
			for (int x = first.x; x <= last.x; ++x) {
				const auto room = level.room_at({x, y});
				require(room.has_value() == level.is_room({x, y}), "Room index disagrees with the map");
				if (room)
					rooms.insert(*room);
			}
		}
		require(rooms.size() == level.room_count(), "Room index contains unreachable rooms");
		state.seed_room_encounters(random);
		const auto seeded = state.seeded_room_encounters();
		require(state.room_encounters_seeded(), "Seeding did not complete");
		require(seeded.size() == std::min<std::size_t>(9, rooms.size()), "Wrong number of occupied rooms");
		for (auto id : seeded) {
			require(rooms.contains(id) && state.has_room_encounter(id), "Invalid or duplicate occupied room");
			state.clear_room_encounter(id);
			require(!state.has_room_encounter(id), "Cleared encounter remains active");
		}
		state.clear_room_encounters();
		require(!state.room_encounters_seeded() && state.seeded_room_encounters().empty(), "Encounter reset failed");
	}
}

auto check_encounters(Context &ctx, Game &game) -> void {
	const auto &tables = *ctx.resources->encounters;
	require(tables.loaded(), "Could not load encounter tables");
	EncounterGenerator generator{*ctx.resources->monsters, tables};
	std::cout << "RNG " << ctx.random->get(1, 1000000) << ' ' << Dice{3, 100}.roll() << '\n';
	std::size_t total_rooms{};
	for (int depth = -1; depth >= -10; --depth) {
		std::cout << "Checking depth " << depth << '\n';
		auto level = ctx.resources->levels->get(depth);
		require(level.has_value() && tables.has(depth), "Missing dungeon level or encounter table");
		if (depth == -7) {
			check_starting_route(*level, {10, 7}, Enums::Map::Direction::SOUTH);
			check_starting_route(*level, {5, 1}, Enums::Map::Direction::EAST);
		}
		if (depth == -1) {
			check_starting_route(*level, {2, 1}, Enums::Map::Direction::NORTH);
			check_starting_route(*level, {1, 1}, Enums::Map::Direction::WEST);
		}
		game.state->set_current_level(&*level);
		check_rooms(*game.state, *ctx.random);
		total_rooms += level->room_count();
		const auto &limits = tables.get(depth);
		const auto encounter = generator.generate_for_depth(depth);
		require(!encounter.groups().empty() && encounter.groups().size() <= limits.max_groups, "Invalid group count");
		for (const auto &group : encounter.groups()) {
			std::cout << "GROUP " << depth << ' ' << static_cast<int>(group.type_id()) << ' ' << group.monsters().size()
					  << '\n';
			require(!group.monsters().empty() && group.monsters().size() <= limits.max_monsters_per_group,
					"Invalid group size");
			const auto type = ctx.resources->monsters->get(group.type_id());
			for (const auto &monster : group.monsters()) {
				require(monster.get_type_id() == group.type_id(), "Monster does not match its group");
				require(monster.get_alive() && monster.get_awake(), "Encounter spawned an incapacitated monster");
				require(!monster.get_known() && !monster.get_silenced(), "Incorrect initial encounter status");
				require(monster.get_current_hp() == monster.get_max_hp(), "Monster spawned injured");
				require(monster.get_name() == type.get_known_name(), "Encounter name disagrees with the bestiary");
				require(monster.get_current_ac() == type.get_armour_class(), "Incorrect starting armor class");
			}
		}
	}
	require(total_rooms > 0, "No rooms detected on any level");
	std::cout << "Checked " << total_rooms << " rooms across ten levels\n";
}
}
