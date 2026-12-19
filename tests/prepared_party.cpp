#include "core/context.hpp"
#include "development/scenarioparty.hpp"
#include "game/game.hpp"
#include "test_assert.hpp"
#include "types/character/magic.hpp"
#include "types/meta.hpp"
#include "types/state.hpp"
#include <filesystem>
#include <fstream>
#include <json/reader.h>
#include <set>
#include <stdexcept>
#include <string_view>

namespace Sorcery::Test {
namespace {
	auto check_loadout(const Character &hero, const Json::Value &row) -> void {
		const auto &items{row["inventory"]};
		require(hero.inventory.size() == items.size(), "Wrong inventory size");
		for (unsigned int i{0}; i < items.size(); ++i) {
			const auto &item{hero.inventory.items().at(i)};
			require(enum_name(item.get_type_id()) == items[i]["type"].asString(), "Item order changed");
			require(item.get_known() == items[i]["known"].asBool(), "Identification changed");
			require(item.get_equipped() == items[i]["equipped"].asBool(), "Equipment changed");
		}
		std::set<std::string> expected;
		for (const auto &spell : row["known_spells"])
			expected.insert(spell.asString());
		const auto magic{hero.magic()};
		for (const auto &spell : magic.get_spells())
			if (spell.known)
				require(expected.erase(std::string{enum_name(spell.id)}) == 1, "Unexpected learned spell");
		require(expected.empty(), "Missing learned spell");
		for (auto i{0u}; i < 7; ++i) {
			require(magic.mage_current_spellpoints().at(i + 1) == row["arcane"][i].asUInt(), "Wrong arcane points");
			require(magic.priest_current_spellpoints().at(i + 1) == row["divine"][i].asUInt(), "Wrong divine points");
		}
	}

	auto check_roster(Game &game, const Json::Value &members) -> void {
		require(game.state->get_party_characters() == std::vector{1u, 2u, 3u, 4u, 5u, 6u}, "Party order changed");
		require(game.characters.size() == 6, "Unexpected roster size");
		for (const auto &row : members) {
			const auto &hero{game.characters.at(row["id"].asUInt())};
			require(hero.get_name() == row["name"].asString(), "Wrong character name");
			require(enum_name(hero.get_class()) == row["class"].asString(), "Wrong class");
			require(enum_name(hero.get_race()) == row["race"].asString(), "Wrong race");
			require(enum_name(hero.get_alignment()) == row["alignment"].asString(), "Wrong alignment");
			require(hero.get_level() == row["level"].asInt() && hero.get_cur_xp() < hero.get_next_xp(), "Wrong level");
			require(hero.get_location() == Enums::Character::Location::PARTY, "Hero missing from party");
			require(hero.get_current_hp() == row["hp"].asInt() && hero.get_max_hp() == row["max_hp"].asInt(),
					"Wrong HP");
			require(enum_name(hero.get_status()) == row["status"].asString(), "Wrong status");
			require(hero.get_gold() == row["gold"].asUInt(), "Wrong gold");
			check_loadout(hero, row);
			for (const auto &[attribute, score] : hero.get_cur_attr())
				require(score == row["attributes"][std::string{enum_name(attribute)}].asInt(), "Wrong attribute");
		}
	}

	auto reject(Context &ctx, Game &game, const Json::Value &input, std::string_view reason) -> void {
		try {
			prepare_scenario_party(ctx, game, input);
		} catch (const std::invalid_argument &error) {
			require(std::string_view{error.what()}.contains(reason), "Wrong validation failure");
			require(game.characters.empty() && !game.state->party_has_members(), "Invalid input changed the party");
			return;
		}
		throw AssertionFailure{"Invalid party accepted"};
	}
}

auto check_prepared_party(Context &ctx, Game &game, const std::filesystem::path &fixture) -> void {
	std::ifstream file{fixture};
	require(file.good(), "Missing experienced party fixture");
	Json::Value source;
	file >> source;
	auto invalid{source};
	invalid["party"][5]["id"] = 1;
	reject(ctx, game, invalid, "duplicate");
	invalid = source;
	invalid["party"][5]["attributes"]["IQ"] = 9;
	reject(ctx, game, invalid, "class");
	invalid = source;
	invalid["party"][0]["hp"] = 73;
	reject(ctx, game, invalid, "hp");
	invalid = source;
	invalid["version"] = 2;
	reject(ctx, game, invalid, "version");
	invalid = source;
	invalid["party"][0]["inventory"][0]["type"] = "NOT_AN_ITEM";
	reject(ctx, game, invalid, "item type");
	invalid = source;
	invalid["party"][5]["inventory"][0]["type"] = "PLATE_MAIL";
	reject(ctx, game, invalid, "equip");
	invalid = source;
	invalid["party"][0]["inventory"][1]["charges"] = 4;
	reject(ctx, game, invalid, "charges");
	invalid = source;
	invalid["party"][0]["known_spells"].append("DIOS");
	reject(ctx, game, invalid, "casting ability");
	invalid = source;
	invalid["party"][3]["divine"][1] = 10;
	reject(ctx, game, invalid, "spell points");
	prepare_scenario_party(ctx, game, source);
	check_roster(game, source["party"]);
	game.save_game();
	game.characters.clear();
	game.state->clear_party();
	game.load_game();
	check_roster(game, source["party"]);

	// Only the priest's remaining second-level points change on the second start.
	auto variant{source};
	variant["party"][3]["divine"][1] = 0;
	game.wipe_data();
	game.reset();
	prepare_scenario_party(ctx, game, variant);
	check_roster(game, variant["party"]);
	require(source["party"][3]["divine"][1].asUInt() == 1, "Original loadout changed");
}
}
