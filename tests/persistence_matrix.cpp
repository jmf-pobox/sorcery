#include "common/cereal.hpp"
#include "core/context.hpp"
#include "core/resources.hpp"
#include "game/game.hpp"
#include "resources/itemstore.hpp"
#include "resources/levelstore.hpp"
#include "test_assert.hpp"
#include "types/character/magic.hpp"
#include "types/state.hpp"
#include <sstream>

namespace Sorcery::Test {
namespace {
	template <class Writer, class Reader, class T> auto round_trip(const T &source, T &loaded) -> void {
		std::stringstream data;
		{
			Writer archive{data};
			archive(source);
		}
		Reader archive{data};
		archive(loaded);
	}
	auto check_item(const Item &source, const Item &loaded) -> void {
		require(source.get_type_id() == loaded.get_type_id() && source.get_category() == loaded.get_category(),
				"Item type changed");
		require(source.get_display_name() == loaded.get_display_name() && source.get_name() == loaded.get_name(),
				"Item name changed");
		require(source.get_regen() == loaded.get_regen(), "Item regeneration changed");
		require(source.get_known() == loaded.get_known() && source.get_usable() == loaded.get_usable() &&
					source.get_marked() == loaded.get_marked() && source.get_cursed() == loaded.get_cursed() &&
					source.get_equipped() == loaded.get_equipped(),
				"Item flags changed");
	}
	auto check_catalog(const ItemStore &catalog) -> void {
		const auto types{catalog.get_all_types()};
		require(types.size() == 101, "Incomplete item catalog");
		int rates{};
		for (const auto &type : types) {
			if (type.get_regen() != 0)
				++rates;
			for (const bool known : {false, true}) {
				Item source{type, true};
				source.set_known(known);
				source.set_marked(true);
				Item binary, xml;
				round_trip<cereal::BinaryOutputArchive, cereal::BinaryInputArchive>(source, binary);
				round_trip<cereal::XMLOutputArchive, cereal::XMLInputArchive>(source, xml);
				check_item(source, binary);
				check_item(source, xml);
			}
		}
		require(rates == 4, "Missing passive HP effects");
	}
	auto check_party(Context &ctx, Game &game) -> void {
		const auto id{game.state->get_party_characters().at(0)};
		auto &hero{game.characters.at(id)};
		hero.set_gold(352);
		hero.grant_xp(173);
		hero.adjust_max_hp(10);
		hero.set_current_hp(3);
		hero.inventory.items().front().set_marked(true);
		game.state->set_latumapic(true);
		game.state->set_maporfic(true);
		game.state->set_lit(17);
		using enum Enums::Character::Status;
		for (const auto status : {OK, HELD, DEAD}) {
			hero.set_status(status);
			hero.set_current_hp(status == DEAD ? 0 : 3);
			hero.set_poisoned_rate(status == HELD ? 2 : 0);
			game.save_game();
			Game binary{ctx, Game::Initialisation::EMPTY};
			round_trip<cereal::BinaryOutputArchive, cereal::BinaryInputArchive>(game, binary);
			Game ordinary{ctx, Game::Initialisation::EMPTY};
			ordinary.load_game();
			ordinary.post_construct(ctx);
			for (auto *loaded : {&binary, &ordinary}) {
				const auto &state{*loaded->state};
				require(state.get_party_characters() == game.state->get_party_characters(), "Party changed");
				require(state.get_lit_turns() == 17 && state.get_maporifc() && state.get_latumapic(),
						"Spell effect changed");
				auto &restored{loaded->characters.at(id)};
				require(restored.abilities() == hero.abilities() && restored.get_cur_attr() == hero.get_cur_attr() &&
							restored.get_status() == status && restored.get_cur_ac() == hero.get_cur_ac(),
						"Character changed");
				require(restored.magic().priest_current_spellpoints() == hero.magic().priest_current_spellpoints(),
						"Spell points changed");
				check_item(hero.inventory.items().front(), restored.inventory.items().front());
				if (status == OK)
					require(restored.apply_regeneration_and_poison() && restored.get_current_hp() == 4,
							"Ring did not heal");
			}
		}
	}

	auto check_map(const State &source, const State &loaded) -> void {
		require(loaded.level && loaded.level->room_count() == source.level->room_count(), "Room count changed");
		require(loaded.room_encounters_seeded() && loaded.seeded_room_encounters() == source.seeded_room_encounters(),
				"Cleared or occupied rooms changed");
		for (int y{0}; y < 20; ++y) {
			for (int x{0}; x < 20; ++x) {
				const Coordinate loc{x, y};
				require(loaded.level->room_at(loc) == source.level->room_at(loc), "Room number changed");
				const auto &before{source.level->at(loc)};
				const auto &after{loaded.level->at(loc)};
				using enum Enums::Map::Direction;
				for (const auto dir : {NORTH, EAST, SOUTH, WEST})
					require(before.wall(dir) == after.wall(dir), "Dungeon edge changed");
				const auto chute{before.has_chute()};
				const auto restored{after.has_chute()};
				require(chute.has_value() == restored.has_value(), "Chute changed");
				if (chute)
					require(chute->to_level == restored->to_level && chute->to_loc == restored->to_loc, "Chute moved");
			}
		}
	}
}

auto check_persistence_matrix(Context &ctx, Game &game) -> void {
	check_catalog(*ctx.resources->items);
	check_party(ctx, game);
	auto &state{*game.state};
	for (int depth{-1}; depth >= -10; --depth) {
		auto level{ctx.resources->levels->get(depth).value()};
		state.set_current_level(&level);
		state.set_depth(depth);
		state.seed_room_encounters(*ctx.random);
		require(!state.seeded_room_encounters().empty(), "Expected occupied rooms");
		state.clear_room_encounter(state.seeded_room_encounters().front());
		// The last cleared room must not cause the engine to repopulate the floor.
		if (depth == -10)
			while (!state.seeded_room_encounters().empty())
				state.clear_room_encounter(state.seeded_room_encounters().front());
		State binary, xml;
		round_trip<cereal::BinaryOutputArchive, cereal::BinaryInputArchive>(state, binary);
		round_trip<cereal::XMLOutputArchive, cereal::XMLInputArchive>(state, xml);
		check_map(state, binary);
		check_map(state, xml);
		if (depth == -9) {
			// Simulate an older stair transition leaving B9 room IDs on six-room B8.
			auto smaller{ctx.resources->levels->get(-8).value()};
			binary.level->set(&smaller);
			State invalid;
			bool rejected{false};
			try {
				round_trip<cereal::BinaryOutputArchive, cereal::BinaryInputArchive>(binary, invalid);
			} catch (const cereal::Exception &error) {
				rejected = std::string_view{error.what()}.contains("Invalid saved room encounters");
			}
			require(rejected, "Invalid room numbers must be reported as a corrupt archive");
		}
	}
}
}
