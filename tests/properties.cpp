#include "core/context.hpp"
#include "core/resources.hpp"
#include "game/game.hpp"
#include "resources/itemstore.hpp"
#include "test_assert.hpp"
#include "types/character/create.hpp"
#include "types/state.hpp"
#include <iostream>
#include <json/reader.h>
#include <json/writer.h>
#include <utility>

namespace Sorcery::Test {
namespace {
	// Only generated game actions cross this boundary. Saves stay in the test's temporary directory.
	auto prepare(Context &ctx, Game &game, const Json::Value &balances) -> void {
		require(balances.isArray() && !balances.empty() && balances.size() <= 7, "Expected one to seven heroes");
		for (const auto &balance : balances) {
			require(balance.isUInt(), "Invalid starting gold");
			Character hero{&ctx};
			hero.create().create_class_alignment(Enums::Character::Class::FIGHTER, Enums::Character::Align::GOOD);
			hero.create().finalise();
			hero.set_gold(balance.asUInt());
			const auto id{game.save_character(hero)};
			game.characters.try_emplace(id, hero);
		}
	}

	auto apply_action(const Context &ctx, Game &game, const Json::Value &action) -> bool {
		require(action.isArray() && action.size() == 2 && action[0].isString() && action[1].isUInt(), "Invalid action");
		const auto op{action[0].asString()};
		const auto value{action[1].asUInt()};
		auto &pack{game.characters.at(1).inventory};
		if (op == "join") {
			require(game.characters.contains(value), "Unknown hero");
			return game.state->add_character_to_party(value);
		}
		if (op == "leave")
			return game.state->remove_character_by_id(value);
		if (op == "add") {
			require(value == 1 || value == 10, "Expected sword or armor");
			return pack.add_type(ctx.resources->items->get_item_type(static_cast<Enums::Items::TypeID>(value)), true);
		}
		if (op == "discard")
			return pack.discard_item(value);
		if (op == "divide")
			game.divvy_party_gold();
		else if (op == "pool")
			game.pool_party_gold(value);
		else if (op == "reload") {
			game.save_game();
			game.characters.clear();
			game.state->clear_party();
			game.load_game();
		} else
			throw AssertionFailure{"Unknown property action"};
		return true;
	}

	auto observe(Game &game) -> Json::Value {
		Json::Value snapshot;
		for (const auto key : {"party", "gold", "items"})
			snapshot[key] = Json::arrayValue;
		for (const auto id : game.state->get_party_characters())
			snapshot["party"].append(id);
		for (auto id{1u}; id <= game.characters.size(); ++id)
			snapshot["gold"].append(game.characters.at(id).get_gold());
		const auto &pack{game.characters.at(1).inventory};
		for (const auto &item : pack.items())
			snapshot["items"].append(std::to_underlying(item.get_type_id()));
		snapshot["free"] = pack.get_empty_slots();
		return snapshot;
	}
}

auto run_properties(Context &ctx, Game &game) -> void {
	Json::Value request;
	std::cin >> request;
	prepare(ctx, game, request["gold"]);
	const auto &actions{request["actions"]};
	require(actions.isArray() && actions.size() <= 100, "Invalid action list");
	Json::Value results{Json::arrayValue};
	for (const auto &action : actions) {
		const auto accepted{apply_action(ctx, game, action)};
		auto snapshot{observe(game)};
		snapshot["accepted"] = accepted;
		results.append(snapshot);
	}
	Json::StreamWriterBuilder writer;
	writer["indentation"] = "";
	std::cout << "PROPERTIES " << Json::writeString(writer, results) << '\n';
}
} // namespace Sorcery::Test
