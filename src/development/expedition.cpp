#include "development/expedition.hpp"
#include "core/context.hpp"
#include "core/resources.hpp"
#include "development/checkpoint.hpp"
#include "development/handoff.hpp"
#include "development/scenarioparty.hpp"
#include "game/game.hpp"
#include "resources/levelstore.hpp"
#include "types/state.hpp"
#include "types/world/level.hpp"
#include "types/world/tile.hpp"
#include <charconv>
#include <cstdlib>
#include <filesystem>
#include <format>
#include <fstream>
#include <json/reader.h>
#include <stdexcept>

namespace Sorcery::Development {
namespace {
	struct Effects {
			int light{};
			bool maporfic{};
			bool latumapic{};
	};

	auto read_effects() -> Effects {
		if (!std::filesystem::exists("effects.json"))
			return {};
		std::ifstream input{"effects.json"};
		Json::Value data;
		if (!input || !(input >> data) || !data.isObject() || data.size() != 3 || !data["maporfic"].isBool() ||
			!data["latumapic"].isBool() || !data["light_turns"].isInt() ||
			data["light_turns"].type() == Json::realValue || data["light_turns"].asInt() < 0)
			throw InvalidExpedition{"Invalid starting spell effects"};
		return {data["light_turns"].asInt(), data["maporfic"].asBool(), data["latumapic"].asBool()};
	}

	auto setting(const Context &ctx, std::string_view name) -> int {
		const auto text{ctx.get_config("Debug", name)};
		int number{};
		const auto *end{text.data() + text.size()};
		const auto [next, error]{std::from_chars(text.data(), end, number)};
		if (error != std::errc{} || next != end)
			throw InvalidExpedition{std::format("{}: expected an integer, got '{}'", name, text)};
		return number;
	}

	auto validate_location(const Context &ctx) -> void {
		const auto depth{setting(ctx, "quick_start_depth")};
		const auto level{ctx.resources->levels->get(depth)};
		if (!level || depth >= 0)
			throw InvalidExpedition{std::format("Unknown dungeon depth {}", depth)};
		const auto x{setting(ctx, "quick_start_x")};
		const auto y{setting(ctx, "quick_start_y")};
		const auto first{level->wrap_bottom_left()};
		const auto last{level->wrap_top_right()};
		if (x < first.x || y < first.y || x > last.x || y > last.y)
			throw InvalidExpedition{std::format("Outside depth {}: ({}, {})", depth, x, y)};
		if (level->at(x, y).is(Enums::Tile::Properties::ROCK))
			throw InvalidExpedition{std::format("Solid rock at ({}, {}) on depth {}", x, y, depth)};
		const auto direction{setting(ctx, "quick_start_dir")};
		if (direction < 0 || direction > 3)
			throw InvalidExpedition{"quick_start_dir: expected 0 through 3"};
	}
}

auto start_expedition(Context &ctx, const std::function<void()> &start_empty_game) -> bool try {
	const auto *root{std::getenv("SORCERY_EXPEDITION")};
	if (!root)
		return false;

	// Starting a new game clears saves. Check the disposable directory before calling back into Application.
	if (!std::filesystem::equivalent(root, std::filesystem::current_path()))
		throw std::runtime_error{"Wrong expedition directory"};
	std::ifstream input{"scenario.json"};
	Json::Value scenario;
	if (!input || !(input >> scenario))
		throw std::runtime_error{"Cannot read expedition"};
	validate_location(ctx);
	const auto effects{read_effects()};
	prepare_scenario_party(ctx, *ctx.game, scenario, start_empty_game);
	ctx.game->save_game();
	Handoff::set_version(scenario["version"].asUInt());
	if (std::getenv("SORCERY_RESUME_CHECKPOINT")) {
		ExplorationCheckpoint::restore(ctx);
	} else {
		// Entering the maze clears the last expedition's spells. Apply this party's spells afterwards.
		ctx.game->enter_maze();
		ctx.game->state->set_lit(effects.light);
		ctx.game->state->set_maporfic(effects.maporfic);
		ctx.game->state->set_latumapic(effects.latumapic);
	}
	return true;
} catch (const std::exception &error) {
	throw InvalidExpedition{error.what()};
}
}
