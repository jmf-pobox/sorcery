#include "core/context.hpp"
#include "game/game.hpp"
#include "game/scenarioparty.hpp"
#include "test_assert.hpp"
#include "types/meta.hpp"
#include "types/state.hpp"
#include <filesystem>
#include <fstream>
#include <json/reader.h>
#include <stdexcept>
#include <string_view>

namespace Sorcery::Test {
namespace {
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
	prepare_scenario_party(ctx, game, source);
	check_roster(game, source["party"]);
	game.save_game();
	game.characters.clear();
	game.state->clear_party();
	game.load_game();
	check_roster(game, source["party"]);
}
}
