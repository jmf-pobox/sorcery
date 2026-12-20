#include "development/expedition.hpp"
#include "core/context.hpp"
#include "development/handoff.hpp"
#include "development/scenarioparty.hpp"
#include "game/game.hpp"
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <json/reader.h>
#include <stdexcept>

auto Sorcery::Development::start_expedition(Context &ctx, const std::function<void()> &start_empty_game) -> bool {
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
	start_empty_game();
	prepare_scenario_party(ctx, *ctx.game, scenario);
	ctx.game->save_game();
	Handoff::set_version(scenario["version"].asUInt());
	return true;
}
