#include "core/context.hpp"
#include "core/resources.hpp"
#include "game/game.hpp"
#include "game/rewardgenerator.hpp"
#include "random_fixture.hpp"
#include "resources/rewardstore.hpp"
#include "test_assert.hpp"
#include "types/state.hpp"
#include <filesystem>
#include <fstream>
#include <limits>
#include <stdexcept>

namespace Sorcery::Test {
namespace {
	using enum Enums::Items::TypeID;
	using enum Enums::Character::Status;

	template <class Error> auto expect_error(RewardGenerator &generator, unsigned id, unsigned multiplier) -> void {
		try {
			(void)generator.generate(id, multiplier);
		} catch (const Error &) {
			return;
		}
		throw AssertionFailure{"Invalid reward calculation accepted"};
	}

	auto generation(Context &ctx, const std::filesystem::path &root) -> void {
		const auto file = root / "rewards.json";
		std::ofstream{file} << R"({"reward":[
			{"id":0,"chest":true,"trap mask":0,"gold":{"dice":"3d1+2","multiplier":7,"factor":2},
			 "items":[{"chance":0,"min":2,"max":2},{"chance":100,"min":1,"max":1}]},
			{"id":1,"chest":false,"trap mask":0,"gold":{"dice":"1d1-3","multiplier":1,"factor":1},"items":[]},
			{"id":2,"chest":true,"trap mask":0,"gold":{"dice":"2d1","multiplier":4294967295,"factor":4294967295},"items":[]},
			{"id":3,"chest":false,"trap mask":0,"items":[]}
		]})";
		const RewardStore store{file};
		RewardGenerator generator{*ctx.random, store};
		for (unsigned seed = 0; seed < 100; ++seed) {
			RandomFixture::seed(*ctx.random, seed);
			const auto result = generator.generate(0, 3);
			require(result.gold == 210, "Dice modifier or gold multiplier applied incorrectly");
			require(result.items == std::vector{LONG_SWORD}, "Guaranteed or impossible drop violated");
		}
		require(generator.generate(1).gold == 0, "Negative roll wrapped");
		require(generator.generate(3).gold == 0, "Absent gold formula produced gold");
		expect_error<std::overflow_error>(generator, 2, 1);
		expect_error<std::invalid_argument>(generator, 0, 0);
		expect_error<std::out_of_range>(generator, 4, 1);

		RewardGenerator actual{*ctx.random, *ctx.resources->rewards};
		for (const auto &definition : ctx.resources->rewards->get_all_types()) {
			RandomFixture::seed(*ctx.random, 123);
			const auto first = actual.generate(definition.get_id());
			RandomFixture::seed(*ctx.random, 123);
			const auto second = actual.generate(definition.get_id(), 2);
			require(first.items == second.items && first.gold * 2 == second.gold, "Reward replay diverged");
			require(first.items.size() <= definition.get_item_rolls().size(), "Extra item roll");
		}
	}
}

auto check_rewards(Context &ctx, Game &game, const std::filesystem::path &root) -> void {
	generation(ctx, root);
	const RewardResult reward{.gold = 601, .items = {LONG_SWORD}};
	const auto empty = game.award_reward(reward);
	require(empty.gold_awarded == 0 && empty.items_lost == reward.items, "Empty party received treasure");
	std::vector<unsigned> party;
	for (int i = 0; i < 6; ++i) {
		Character hero{&ctx};
		hero.create().create_class_alignment(Enums::Character::Class::FIGHTER, Enums::Character::Align::GOOD);
		hero.create().finalise();
		hero.set_gold(0);
		const auto id = game.save_character(hero);
		game.characters.emplace(id, hero);
		party.push_back(id);
	}
	game.state->set_party(party);
	const auto split = game.award_reward({.gold = 600});
	require(split.gold_per_character == 100 && split.gold_awarded == 600, "Incorrect party division");
	for (auto id : party)
		require(game.characters.at(id).get_gold() == 100, "Unequal initial shares");
	game.characters.at(party.back()).set_status(DEAD);
	const auto survivors = game.award_reward({.gold = 601});
	require(survivors.gold_recipients == 5 && survivors.gold_awarded == 500, "Redistributed absent shares");
	require(game.characters.at(party.back()).get_gold() == 100, "Dead character received gold");
	for (auto id : party)
		game.characters.at(id).set_status(DEAD);
	const auto lost = game.award_reward(reward);
	require(lost.items_lost == reward.items && !lost.gold_recipients, "Dead party collected treasure");
	const auto id = party.front();
	auto &hero = game.characters.at(id);
	hero.set_status(OK);
	const auto special = game.award_reward({.items = {AMULET_OF_WERDNA, KEY_OF_GOLD, LONG_SWORD}});
	require(special.items_awarded.size() == 3 && special.items_lost.empty(), "Active recipient skipped");
	require(hero.inventory.get(1).get_known() && hero.inventory.get(2).get_known(), "Special item not identified");
	require(!hero.inventory.get(3).get_known(), "Ordinary loot should start unidentified");
	game.save_game();
	game.load_game();
	auto &restored = game.characters.at(id);
	require(restored.get_gold() == 200 && restored.inventory.size() == 3, "Reload lost treasure");
	constexpr auto limit = std::numeric_limits<unsigned>::max();
	restored.set_gold(limit - 2);
	const auto capped = game.award_reward({.gold = 600});
	require(capped.gold_awarded == 2 && restored.get_gold() == limit, "Recipient balance wrapped");
	while (!restored.inventory.is_full())
		restored.inventory.add(Item{});
	game.characters.at(party[1]).set_status(OK);
	game.state->set_party({id, party[1]});
	// Choose a seed that starts at the full pack on either standard library.
	for (unsigned seed = 0; seed < 100; ++seed) {
		RandomFixture::seed(*ctx.random, seed);
		if (ctx.random->get(0, 1) != 0)
			continue;
		RandomFixture::seed(*ctx.random, seed);
		const auto full = game.award_reward({.items = {LONG_SWORD}});
		require(full.items_lost == reward.items && full.items_awarded.empty(), "Full pack incorrectly retried");
		require(game.characters.at(party[1]).inventory.is_empty(), "Item leaked to another member");
		return;
	}
	throw AssertionFailure{"No seed selected the first pack"};
}
}
