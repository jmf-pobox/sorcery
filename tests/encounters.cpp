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
#include <algorithm>
#include <iostream>
#include <set>

namespace Sorcery::Test {
namespace {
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
