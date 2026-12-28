#include "core/context.hpp"
#include "core/controller/menubuilder.hpp"
#include "development/scenarioparty.hpp"
#include "game/game.hpp"
#include "random_fixture.hpp"
#include "test_assert.hpp"
#include "types/character/create.hpp"
#include "types/character/magic.hpp"
#include "types/dice.hpp"
#include "types/meta.hpp"
#include "types/state.hpp"
#include <array>
#include <filesystem>
#include <format>
#include <fstream>
#include <json/reader.h>
#include <limits>
#include <set>
#include <stdexcept>
#include <string_view>

namespace Sorcery::Test {
namespace {
	template <typename T>
	concept CanRefreshParty = requires(T creation) { creation.refresh_derived_abilities(); };
	template <typename T>
	concept CanTeachSpell = requires(T magic) { magic.learn_spell(Enums::Magic::SpellID::MILWA); };
	template <typename T>
	concept CanSetSeed = requires(T random) { random.seed(1u); };

	// Test setup must not add public controls to the game.
	static_assert(!CanRefreshParty<CharacterCreate>);
	static_assert(!CanTeachSpell<CharacterMagic>);
	static_assert(!CanSetSeed<Random>);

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

	auto check_bonuses(const Character &hero, unsigned int id) -> void {
		// Expectations for Gareth, Mira, Pip, Clara, Ansel and Rowan, in fixture ID order.
		using enum Enums::Character::Ability;
		const auto check = [&](Enums::Character::Ability key, const char *name, std::array<int, 6> scores) {
			const auto expected{scores.at(id - 1)};
			const auto actual{hero.abilities().at(key)};
			if (expected != actual)
				throw AssertionFailure{
					std::format("{} {}: expected {}, observed {}", hero.get_name(), name, expected, actual)};
		};
		check(ATTACK_MODIFIER, "attack", {2, 1, 0, 0, 0, 0});
		check(BONUS_DAMAGE, "damage", {2, 1, 0, 0, 0, 0});
		check(UNARMED_DAMAGE, "unarmed damage", {6, 5, 4, 4, 4, 4});
		check(MAGE_SPELL_LEARN, "mage learning", {0, 0, 0, 0, 55, 62});
		check(PRIEST_SPELL_LEARN, "priest learning", {0, 0, 0, 56, 53, 0});
		check(IDENTIFY_FOES, "identify foes", {30, 30, 33, 40, 41, 39});
		check(VITALITY_BONUS, "vitality bonus", {1, 2, 0, 0, 0, 0});
		check(BONUS_HIT_POINTS, "HP bonus", {1, 2, 0, 0, 0, 0});
		check(DEAD_RESURRECT, "resurrection", {98, 100, 86, 92, 86, 89});
		check(ASHES_RESURRECT, "ashes", {88, 91, 76, 82, 76, 79});
		check(DI_KADORTO_RESURRECT, "resurrection spell", {64, 68, 48, 56, 48, 52});
		check(INITIATIVE_MODIFIER, "initiative", {0, 0, -4, 0, 0, 0});
		check(IDENTIFY_TRAP, "trap detection", {13, 12, 95, 12, 11, 14});
		// The game's floating-point calculation at agility 18 yields 9 or 10 depending
		// on compiler contraction. Compare Pip with a fresh native calculation on this build.
		if (hero.get_class() == Enums::Character::Class::THIEF) {
			auto reference{hero};
			reference[ACTIVATE_TRAP] = -1;
			reference.create().finalise();
			require(hero.abilities().at(ACTIVATE_TRAP) == reference[ACTIVATE_TRAP], "Stale thief trap activation");
		} else {
			require(hero.abilities().at(ACTIVATE_TRAP) == 100, "Wrong trap activation");
		}
		check(BASE_AVOID_PIT, "avoid pit", {52, 48, 72, 48, 44, 56});
		check(BASE_RESIST_BONUS, "resistance", {3, 4, 4, 4, 2, 4});
		check(EQUIPMENT_INTACT_ON_WIPE, "equipment survival", {52, 57, 80, 61, 52, 57});
		check(RESISTANCE_VS_POISON_PARALYSIS, "poison", {7, 7, 0, 0, 0, 0});
		check(RESISTANCE_VS_CRITICAL_HIT, "critical hit", {7, 7, 0, 0, 0, 0});
		check(RESISTANCE_VS_STONING, "stoning", {0, 0, 0, 9, 4, 0});
		check(RESISTANCE_VS_BREATH_ATTACKS, "breath", {0, 0, 0, 0, 6, 2});
		check(RESISTANCE_VS_POISON_GAS_TRAP, "poison gas", {0, 4, 7, 0, 0, 0});
		check(RESISTANCE_VS_MAGE_PRIEST_TRAP, "magic trap", {0, 0, 2, 0, 4, 7});
		check(RESISTANCE_VS_SILENCE, "silence", {0, 0, 3, 0, 4, 7});
	}

	auto check_exploration_hp(Context &ctx, Game &game) -> void {
		using enum Enums::Character::Status;
		const auto &gareth{game.characters.at(1)};
		const auto &mira{game.characters.at(2)};
		auto &ansel{game.characters.at(5)};
		const auto &rowan{game.characters.at(6)};
		const auto before{mira.get_current_hp()};
		RandomFixture::seed(*ctx.random, 3);
		game.pass_turn();
		require(gareth.get_current_hp() == 3 && mira.get_current_hp() == before && ansel.get_current_hp() == 4,
				"A turn in place changed HP");

		// Mira's poison marks the first successful HP roll for the whole party.
		for (auto step{0}; step < 64 && mira.get_current_hp() == before; ++step)
			game.pass_turn(1, true);
		require(mira.get_current_hp() == before - 2 && gareth.get_current_hp() == 4, "Expected poison and healing");
		require(ansel.get_current_hp() == 1, "Ring of Death did not drain 3 HP");
		require(rowan.get_current_hp() == 0 && rowan.get_status() == DEAD && !rowan.is_poisoned(),
				"Ring of Death and poison should kill a hero with 4 HP and clear poison");

		ansel.set_poisoned_rate(std::numeric_limits<int>::max());
		require(ansel.apply_regeneration_and_poison() && ansel.get_current_hp() == 0 && ansel.get_status() == DEAD,
				"Maximum poison and ring drain wrapped into healing");
		ansel.inventory.add(gareth.inventory.items().back());
		require(ansel.inventory.get_regeneration() == -2, "Healing should offset one point of ring drain");

		auto full_health{gareth};
		full_health[Enums::Character::Ability::MAX_HP] = std::numeric_limits<int>::max();
		full_health.set_current_hp(full_health.get_max_hp());
		require(full_health.apply_regeneration_and_poison() && full_health.get_status() == OK &&
					full_health.get_current_hp() == full_health.get_max_hp(),
				"Healing at maximum HP killed a healthy hero");
	}

	auto check_refresh(Character &hero) -> void {
		using enum Enums::Character::Ability;
		auto copy{hero};
		copy[HP_GAIN_PER_TURN] = 2;
		copy[HP_LOSS_PER_TURN] = 1;
		copy[POISON_STRENGTH] = 3;
		copy[BONUS_PRIEST_SPELLS] = 1;
		copy[BONUS_MAGE_SPELLS] = 2;
		copy[CURRENT_ARMOUR_CLASS] = 4;
		const auto before{copy.abilities()};
		copy.attributes()[Enums::Character::Attribute::STRENGTH] = 18;
		ScenarioCharacter::refresh(copy);
		require(copy[ATTACK_MODIFIER] == 3, "Strength 18 must grant +3");
		copy.attributes()[Enums::Character::Attribute::STRENGTH] = 17;
		ScenarioCharacter::refresh(copy);
		require(copy.abilities() == before, "Recalculating bonuses changed unrelated abilities");
		require(copy.magic().mage_current_spellpoints() == hero.magic().mage_current_spellpoints() &&
					copy.magic().priest_current_spellpoints() == hero.magic().priest_current_spellpoints(),
				"Spell points changed");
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
			check_bonuses(hero, row["id"].asUInt());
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

auto check_prepared_party(Context &ctx, Game &game, const std::filesystem::path &fixture,
						  const std::filesystem::path &characters) -> void {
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
	invalid["party"][0]["poison"] = -1;
	reject(ctx, game, invalid, "poison");
	invalid = source;
	invalid["party"][0]["status"] = "DEAD";
	reject(ctx, game, invalid, "hp");
	invalid = source;
	for (auto &member : invalid["party"])
		member["status"] = "HELD";
	reject(ctx, game, invalid, "active");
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
	invalid["party"][0]["inventory"][0]["type"] = "PLATE_PLUS_2_NEUTRAL";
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
	check_refresh(game.characters.at(1));
	game.wipe_data();
	game.reset();
	// Simulate a failed install of the second character without relying on file permissions.
	const auto blocked{characters / "2.json"};
	std::filesystem::create_directories(blocked);
	bool failed{false};
	try {
		prepare_scenario_party(ctx, game, source);
	} catch (const std::filesystem::filesystem_error &) {
		failed = true;
	}
	require(failed && std::filesystem::is_directory(blocked), "Expected a failed second character save");
	require(!std::filesystem::exists(characters / "1.json"), "Failed roster left a saved hero");
	require(game.characters.empty() && !game.state->party_has_members(), "Failed save changed the live roster");
	std::filesystem::remove(blocked);
	prepare_scenario_party(ctx, game, source);
	check_roster(game, source["party"]);
	for (const auto seed : {7u, 817294u}) {
		game.wipe_data();
		game.reset();
		RandomFixture::seed(*ctx.random, seed);
		Dice::_random.seed(seed);
		prepare_scenario_party(ctx, game, source);
		check_roster(game, source["party"]);
	}
	// Only the priest's remaining second-level points change on the final start.
	auto variant{source};
	variant["party"][3]["divine"][1] = 0;
	game.wipe_data();
	game.reset();
	prepare_scenario_party(ctx, game, variant);
	check_roster(game, variant["party"]);
	require(source["party"][3]["divine"][1].asUInt() == 1, "Original loadout changed");
	game.wipe_data();
	game.reset();
	variant["party"][0]["hp"] = 3;
	variant["party"][1]["poison"] = 2;
	variant["party"][2]["status"] = "HELD";
	variant["party"][3]["status"] = "DEAD";
	variant["party"][3]["hp"] = 0;
	Json::Value ring;
	ring["type"] = "RING_OF_HEALING";
	ring["known"] = true;
	ring["equipped"] = false;
	variant["party"][0]["inventory"].append(ring);
	ring["type"] = "RING_OF_DEATH";
	ring["equipped"] = true;
	for (const auto slot : {4, 5}) {
		variant["party"][slot]["inventory"].append(ring);
		variant["party"][slot]["hp"] = 4;
	}
	variant["party"][5]["poison"] = 1;
	prepare_scenario_party(ctx, game, variant);
	require(game.characters.at(1).get_current_hp() == 3 && game.characters.at(2).get_poisoned_rate() == 2,
			"Missing injury or poison");
	require(game.characters.at(3).get_status() == Enums::Character::Status::HELD &&
				game.characters.at(4).get_status() == Enums::Character::Status::DEAD &&
				game.characters.at(4).get_current_hp() == 0,
			"Missing starting conditions");
	check_exploration_hp(ctx, game);

	// Start with the original conditions again after the ring and poison checks.
	game.wipe_data();
	game.reset();
	prepare_scenario_party(ctx, game, variant);

	using enum Enums::Character::Location;
	using enum Enums::Character::Status;
	game.characters.at(1).set_status(ASLEEP);
	game.characters.at(2).set_status(AFRAID);
	game.characters.at(5).set_status(STONED);
	game.characters.at(6).set_status(ASHES);
	game.state->set_party({3, 2, 4, 5, 1, 6});
	game.return_party_to_town();
	require(game.state->get_party_characters() == std::vector{2u, 1u}, "Wrong party after returning to town");
	require(!game.characters.at(2).is_poisoned(), "Poison persisted after returning to town");
	for (const auto id : {1u, 2u}) {
		require(game.characters.at(id).get_location() == PARTY, "Healthy hero left the party");
		require(game.characters.at(id).get_status() == OK, "Temporary combat status persisted in town");
	}
	for (const auto id : {3u, 4u, 5u, 6u}) {
		const auto &patient{game.characters.at(id)};
		require(patient.get_location() == TEMPLE, "Patient did not reach the temple");
		require(!patient.coordinate && !patient.depth, "Patient kept a maze location");
	}

	auto &lost{game.characters.at(2)};
	lost.set_status(LOST);
	lost.set_current_hp(0);
	lost.coordinate = Coordinate{1, 1};
	lost.depth = -1;
	game.return_party_to_town();
	require(game.state->get_party_characters() == std::vector{1u}, "Lost hero stayed in the party");
	require(lost.get_status() == LOST && lost.get_location() == NO_LOCATION, "Lost hero can still rejoin");
	require(!lost.coordinate && !lost.depth, "Lost hero kept the previous maze location");
	game.save_game();
	game.characters.clear();
	game.state->clear_party();
	game.load_game();
	require(game.state->get_party_characters() == std::vector{1u}, "Lost hero rejoined after loading");
	require(game.characters.at(2).get_status() == LOST && game.characters.at(2).get_location() == NO_LOCATION,
			"Lost hero's permanent state did not survive loading");

	game.characters.at(4).set_location(MAZE);
	game.characters.at(5).set_location(TAVERN); // A patient saved before explicit temple routing.
	MenuBuilder menus{ctx};
	std::vector<std::string> items;
	std::vector<int> ids;
	menus.build("temple_heal_menu", 40, items, ids, false);
	require(ids == std::vector{3, 5, 6}, "Temple listed a stranded or lost hero, or hid a town patient");
	game.characters.at(2).set_location(TAVERN); // Older saves can put a lost hero in the tavern.
	menus.build("add_menu", 40, items, ids, false);
	require(ids == std::vector{5}, "Tavern offered a permanently lost hero");
}
}
