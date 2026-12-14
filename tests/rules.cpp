#include "types/dice.hpp"
#include <catch2/catch_test_macros.hpp>
#include <catch2/generators/catch_generators.hpp>

using namespace Sorcery;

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
