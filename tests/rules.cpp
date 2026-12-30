#include "common/enum.hpp"
#include "types/character/character.hpp"
#include "types/character/create.hpp"
#include "types/dice.hpp"
#include "types/item/itemtype.hpp"
#include "types/state.hpp"
#include "types/world/level.hpp"
#include "types/world/tile.hpp"
#include <algorithm>
#include <catch2/catch_test_macros.hpp>
#include <catch2/generators/catch_generators.hpp>
#include <limits>
#include <random>

using namespace Sorcery;

TEST_CASE("Multiple dice use independent draws and apply the modifier once", "[dice][specification]") {
	Dice::_random.seed(817294);
	std::mt19937_64 reference{817294};
	std::uniform_int_distribution<unsigned int> face(1, 6);
	const Dice dice{3, 6, -4};
	CHECK(dice.roll_min() == -1);
	CHECK(dice.roll_max() == 14);
	for (int i = 0; i < 32; ++i) {
		int expected = -4;
		for (int die = 0; die < 3; ++die)
			expected += static_cast<int>(face(reference));
		REQUIRE(dice.roll() == expected);
	}
}

TEST_CASE("Dice notation preserves count, faces and signed modifier", "[dice][specification]") {
	const auto [notation, maximum] = GENERATE(table<std::string, int>({{"1d4", 4}, {"2d6+3", 15}, {"3d10-2", 28}}));
	const Dice dice{std::string{notation}};
	CAPTURE(notation);
	REQUIRE(dice.str() == notation);
	REQUIRE(dice.roll_max() == maximum);
	Dice::_random.seed(12345);
	for (int i = 0; i < 100; ++i) {
		const auto rolled = dice.roll();
		REQUIRE(rolled >= static_cast<int>(dice.num) + dice.mod);
		REQUIRE(rolled <= maximum);
	}
}

TEST_CASE("Invalid dice expressions yield no damage", "[dice][characterization]") {
	const Dice dice{std::string{GENERATE("", "d6", "not dice", "1d4 extra")}};
	REQUIRE(dice.roll() == 0);
}

TEST_CASE("Class selection observes score and alignment boundaries", "[character][characterization]") {
	using enum Enums::Character::Attribute;
	using enum Enums::Character::Class;
	using enum Enums::Character::Align;
	const auto alignment = GENERATE(GOOD, NEUTRAL, EVIL);
	const auto score = GENERATE(10, 11, 12, 18);
	Sorcery::Character candidate{};
	candidate.create().set_alignment(alignment);
	for (auto attribute : {STRENGTH, IQ, PIETY, VITALITY, AGILITY, LUCK})
		candidate.attributes()[attribute] = score;
	candidate.create().set_possible_classes();
	const auto eligible = candidate.create().get_possible_classes();
	CAPTURE(score, alignment);
	CHECK(eligible.at(FIGHTER) == (score >= 11));
	CHECK(eligible.at(MAGE) == (score >= 11));
	CHECK(eligible.at(PRIEST) == (score >= 11 && alignment != NEUTRAL));
	CHECK(eligible.at(THIEF) == (score >= 11 && alignment != GOOD));
	CHECK(eligible.at(BISHOP) == (score >= 12 && alignment != NEUTRAL));
	CHECK(eligible.at(LORD) == (score == 18 && alignment == GOOD));
	CHECK(eligible.at(SAMURAI) == (score == 18 && alignment != EVIL));
	CHECK(eligible.at(NINJA) == (score == 18 && alignment != GOOD));
}

TEST_CASE("Level eligibility currently requires exceeding the threshold", "[character][characterization]") {
	using enum Enums::Character::Ability;
	Sorcery::Character hero{};
	hero[NEXT_LEVEL_XP] = 1000;
	hero[CURRENT_XP] = 999;
	REQUIRE_FALSE(hero.can_level());
	REQUIRE(hero.grant_xp(1) == 1000);
	REQUIRE_FALSE(hero.can_level());
	hero.grant_xp(1);
	REQUIRE(hero.can_level());
}

TEST_CASE("Healing caps at maximum HP and excess damage kills", "[character][specification]") {
	using enum Enums::Character::Ability;
	Sorcery::Character hero{};
	hero[MAX_HP] = 12;
	hero[CURRENT_HP] = 7;
	hero.heal(std::numeric_limits<unsigned int>::max());
	REQUIRE(hero.get_current_hp() == 12);
	hero.heal(50);
	REQUIRE(hero.get_current_hp() == 12);
	REQUIRE(hero.damage(11));
	REQUIRE(hero.get_current_hp() == 1);
	REQUIRE_FALSE(hero.damage(2));
	REQUIRE(hero.get_current_hp() == 0);
	REQUIRE(hero.get_status() == Enums::Character::Status::DEAD);
}

TEST_CASE("A purchase and refund restore the original balance", "[character][specification]") {
	Sorcery::Character hero{};
	hero.set_gold(80);
	hero.grant_gold(-80);
	REQUIRE(hero.get_gold() == 0);
	hero.grant_gold(80);
	REQUIRE(hero.get_gold() == 80);
}

TEST_CASE("Every carried item contributes to regeneration", "[inventory][specification]") {
	Inventory pack;
	ItemType item{};
	item.set_regen(1);
	REQUIRE(pack.add_type(item, true));
	REQUIRE(pack.add_type(item, false));
	REQUIRE(pack.get_regeneration() == 2);
	item.set_regen(-3);
	REQUIRE(pack.add_type(item, true));
	REQUIRE(pack.get_regeneration() == -1);
}

TEST_CASE("Carried healing keeps its full total before poison and drain", "[inventory][specification]") {
	Inventory pack;
	ItemType item{};
	item.set_regen(std::numeric_limits<int>::max());
	REQUIRE(pack.add_type(item, true));
	item.set_regen(1);
	REQUIRE(pack.add_type(item, true));
	REQUIRE(pack.get_regeneration() == static_cast<long long>(std::numeric_limits<int>::max()) + 1);
	item.set_regen(-3);
	REQUIRE(pack.add_type(item, true));
	REQUIRE(pack.get_regeneration() == std::numeric_limits<int>::max() - 2);
}

TEST_CASE("Combined item drains cannot wrap into healing", "[inventory][specification]") {
	Inventory pack;
	ItemType item{};
	item.set_regen(std::numeric_limits<int>::min());
	REQUIRE(pack.add_type(item, true));
	item.set_regen(-3);
	REQUIRE(pack.add_type(item, true));
	REQUIRE(pack.get_regeneration() == static_cast<long long>(std::numeric_limits<int>::min()) - 3);
}

TEST_CASE("Discarding from a full pack opens one slot and preserves order", "[inventory][specification]") {
	Inventory pack;
	REQUIRE(pack.is_empty());
	for (int i = 1; i <= 8; ++i) {
		Item item;
		item.set_name(std::to_string(i));
		pack.add(item);
	}
	REQUIRE(pack.is_full());
	REQUIRE(pack.discard_item(3));
	REQUIRE(pack.get_empty_slots() == 1);
	REQUIRE(pack.get(3).get_name() == "4");
	pack.clear();
	REQUIRE(pack.get_empty_slots() == 8);
}

TEST_CASE("Identification at the threshold fails without revealing the item", "[inventory][characterization]") {
	using enum Enums::Items::IdentifyOutcome;
	Inventory pack;
	pack.add(Item{});
	REQUIRE(pack.identify_item(1, 45, 45, 0) == FAIL);
	REQUIRE(pack.has_unidentified_items());
	REQUIRE(pack.identify_item(1, 44, 45, 0) == SUCCESS);
	REQUIRE_FALSE(pack.has_unidentified_items());
}

TEST_CASE("A party of six wraps selection and rejects a seventh member", "[expedition][specification]") {
	State state;
	for (auto id : {21u, 8u, 7u, 9u, 41u, 2u})
		REQUIRE(state.add_character_to_party(id));
	REQUIRE_FALSE(state.add_character_to_party(12));
	REQUIRE(state.get_next_party_character(2) == 21);
	REQUIRE(state.get_previous_party_character(21) == 2);
	REQUIRE_FALSE(state.get_next_party_character(12));
	REQUIRE(state.remove_character_by_id(8));
	REQUIRE(state.get_party_char(2) == 7);
	REQUIRE(state.add_character_by_id(12));
	REQUIRE(state.get_char_slot(12) == 6);
	state.clear_party();
	REQUIRE_FALSE(state.party_has_members());
}

TEST_CASE("Movement remembers the previous square and light expires", "[expedition][specification]") {
	State state{nullptr};
	state.set_player_pos({2, 3});
	state.set_player_pos({3, 3});
	REQUIRE(state.get_player_prev_pos() == Coordinate{2, 3});
	REQUIRE(state.get_player_pos() == Coordinate{3, 3});
	state.set_lit(2);
	for (const auto turns : {1, 0, 0}) {
		state.pass_turn(1);
		REQUIRE(state.get_lit_turns() == turns);
	}
}

TEST_CASE("Light lasts for the remaining exploration turns", "[expedition][specification]") {
	const auto [elapsed, remaining] = GENERATE(table<unsigned int, int>(
		{{0, 5}, {1, 4}, {3, 2}, {5, 0}, {6, 0}, {std::numeric_limits<unsigned int>::max(), 0}}));
	CAPTURE(elapsed);
	State state{nullptr};
	state.set_lit(5);
	state.pass_turn(elapsed);
	CHECK(state.get_turns() == elapsed);
	CHECK(state.get_lit_turns() == remaining);
	CHECK(state.get_lit() == (remaining > 0));
}

TEST_CASE("Editing a map edge changes movement only in that direction", "[expedition][specification]") {
	using enum Enums::Map::Direction;
	using enum Enums::Tile::Edge;
	const auto facing = GENERATE(NORTH, EAST, SOUTH, WEST);
	Tile tile{Coordinate{4, 6}};
	tile.set(facing, WALL);
	REQUIRE(tile.has(facing, WALL));
	for (auto direction : {NORTH, EAST, SOUTH, WEST})
		REQUIRE(tile.walkable(direction) == (facing != direction));
	tile.set(facing, UNLOCKED_DOOR);
	REQUIRE(tile.walkable(facing));
	tile.reset(facing);
	REQUIRE_FALSE(tile.has(facing));
	REQUIRE(tile.walkable(facing));
	REQUIRE(tile.loc() == Coordinate{4, 6});
}

TEST_CASE("A pit and spinner can be independently removed from a dark tile", "[expedition][specification]") {
	using enum Enums::Tile::Features;
	using enum Enums::Tile::Properties;
	Tile tile;
	tile.set(PIT);
	tile.set(SPINNER);
	tile.set(DARKNESS);
	REQUIRE(tile.has_pit());
	tile.reset(PIT);
	REQUIRE_FALSE(tile.has_pit());
	REQUIRE(tile.has_spinner());
	tile.reset(SPINNER);
	REQUIRE(tile.is(DARKNESS));
	tile.reset(DARKNESS);
	REQUIRE_FALSE(tile.is(DARKNESS));
}

TEST_CASE("Randomized party edits preserve membership and bidirectional selection", "[reliability]") {
	const auto seed = GENERATE(7u, 42u, 12345u);
	std::mt19937 random{seed};
	State state;
	std::vector<unsigned int> roster;
	for (unsigned int step = 1; step <= 500; ++step) {
		CAPTURE(seed, step, roster);
		if (roster.empty() || (roster.size() < 6 && random() % 2 == 0)) {
			REQUIRE(state.add_character_to_party(step));
			roster.push_back(step);
		} else if (random() % 2 == 0) {
			const auto index = random() % roster.size();
			REQUIRE(state.remove_character_by_id(roster[index]));
			roster.erase(roster.begin() + index);
		} else {
			std::shuffle(roster.begin(), roster.end(), random);
			state.reorder_party(roster);
		}
		REQUIRE(state.get_party_characters() == roster);
		for (const auto id : roster) {
			const auto next = state.get_next_party_character(id);
			REQUIRE(next);
			REQUIRE(state.get_previous_party_character(*next) == id);
		}
	}
}
