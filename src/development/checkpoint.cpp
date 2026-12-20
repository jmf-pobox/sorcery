#include "development/checkpoint.hpp"
#include "core/context.hpp"
#include "core/controller/controller.hpp"
#include "core/random.hpp"
#ifdef SORCERY_GUI_PROBES
#include "core/testseed.hpp"
#endif
#include "development/handoff.hpp"
#include "display/ui/popupmanager.hpp"
#include "display/ui/ui.hpp"
#include "game/game.hpp"
#include "types/dice.hpp"
#include "types/state.hpp"
#include "types/world/level.hpp"
#include <SDL_events.h>
#include <SDL_stdinc.h>
#include <algorithm>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>

namespace Sorcery {
namespace {
	// Only the isolated launcher exposes this directory. These local archives are
	// build-specific, unlike player saves. Never read a downloaded checkpoint.
	const std::filesystem::path file{"checkpoints/exploration.bin"};
	constexpr auto limit{32u * 1024u * 1024u};
	bool pending_resume{false};

	auto exploration_screen(const Controller &controller) -> bool {
		// Closing Inspect from camp can leave TAVERN selected even after the dungeon
		// resumes. Only Engine's exploration loop can request a capture here.
		return controller.wants(Enums::Screen::ENGINE) || controller.wants(Enums::Screen::TAVERN);
	}

	auto header() -> std::string {
		const auto *build{std::getenv("SORCERY_CHECKPOINT_BUILD")};
		if (!build || !*build)
			throw std::runtime_error{"Missing checkpoint build identity"};
#ifdef SORCERY_GUI_PROBES
		const auto seed{std::to_string(test_seed().value())};
#else
		const std::string seed{"native"};
#endif
		return std::string{"SORCERY-EXPLORATION-1 "} + build + " " + seed + "\n";
	}

	auto write_checkpoint(const std::string &payload) -> void {
		if (payload.size() > limit)
			throw std::runtime_error{"Checkpoint too large"};
		const auto staging{file.parent_path() / ("pending-" + std::filesystem::current_path().filename().string())};
		if (!std::filesystem::create_directory(staging))
			throw std::runtime_error{"Cannot create checkpoint staging directory"};
		const auto temp{staging / file.filename()};
		std::error_code ignored;
		try {
			std::ofstream output;
			output.exceptions(std::ios::badbit | std::ios::failbit);
			output.open(temp, std::ios::binary);
			output << header() << SDL_crc32(0, payload.data(), payload.size()) << '\n' << payload;
			output.close();
			std::filesystem::rename(temp, file);
		} catch (...) {
			std::filesystem::remove(temp, ignored);
			std::filesystem::remove(staging, ignored);
			throw;
		}
		std::filesystem::remove(staging, ignored);
	}

	auto read_checkpoint() -> std::string {
		if (!std::filesystem::is_regular_file(file))
			throw std::runtime_error{"No exploration checkpoint; press F6 in the maze first"};
		const auto size{std::filesystem::file_size(file)};
		if (size > limit + 256u)
			throw std::runtime_error{"Invalid checkpoint size"};
		std::ifstream input{file, std::ios::binary};
		std::string bytes(size, '\0');
		if (!input.read(bytes.data(), static_cast<std::streamsize>(size)))
			throw std::runtime_error{"Cannot read checkpoint"};
		const auto expected{header()};
		if (!bytes.starts_with(expected))
			throw std::runtime_error{"Incompatible checkpoint version, build or seed"};
		const auto end{bytes.find('\n', expected.size())};
		if (end == std::string::npos || end + 1 >= bytes.size())
			throw std::runtime_error{"Truncated checkpoint"};
		auto payload{bytes.substr(end + 1)};
		if (bytes.substr(expected.size(), end - expected.size()) !=
			std::to_string(SDL_crc32(0, payload.data(), payload.size())))
			throw std::runtime_error{"Damaged checkpoint"};
		return payload;
	}
}

auto ExplorationCheckpoint::requested(const SDL_Event &event) -> bool {
	return event.type == SDL_KEYDOWN && event.key.keysym.sym == SDLK_F6 && !event.key.repeat &&
		   std::getenv("SORCERY_EXPEDITION");
}

auto ExplorationCheckpoint::reject(Context &ctx) -> void {
	std::cerr << "CHECKPOINT_REJECTED Capture requires a stable exploration turn\n";
	ctx.ui->show_notice(ctx.get_string("CHECKPOINT_UNAVAILABLE"));
}

auto ExplorationCheckpoint::capture(Context &ctx, bool transition_pending) -> void try {
	const auto &controller{*ctx.controller};
	const auto &state{*ctx.game->state};
	if (transition_pending || controller.get_busy() || !exploration_screen(controller) ||
		controller.has_flag("want_help") || controller.has_flag("want_return_to_town") ||
		controller.has_flag("want_quit_expedition") || controller.has_flag("want_take_elevator") ||
		ctx.ui->popup_manager->active() || ctx.ui->has_transient() || !state.room_encounters_seeded())
		return reject(ctx);
	std::ostringstream random;
	random << ctx.random->_random << ' ' << Dice::_random;
	std::ostringstream bytes;
	cereal::BinaryOutputArchive archive(bytes);
	// Keep the new session's save ID and key. Restoring the old key prevents leaving through camp.
	archive(ctx.game->characters, ctx.game->state, ctx.game->_events, controller, state.seeded_room_encounters(),
			random.str(), controller.get_monochrome(), controller.get_gamepad_ui_focus());
	// The player archive omits the unidentified display name and passive healing rate.
	for (const auto &[id, hero] : ctx.game->characters)
		for (const auto &item : hero.inventory.items())
			archive(item._uname, item._regeneration);
	write_checkpoint(bytes.str());
	std::cerr << "CHECKPOINT_SAVED turn=" << state.get_turns() << '\n';
	ctx.ui->show_notice(ctx.get_string("CHECKPOINT_SAVED"));
	Handoff::captured(*ctx.game);
} catch (const std::exception &error) {
	std::cerr << "CHECKPOINT_REJECTED " << error.what() << '\n';
	ctx.ui->show_notice(ctx.get_string("CHECKPOINT_FAILED"));
}

auto ExplorationCheckpoint::restore(Context &ctx) -> void {
	std::istringstream bytes{read_checkpoint()};
	cereal::BinaryInputArchive archive(bytes);
	std::vector<std::size_t> occupied;
	std::string random;
	bool monochrome{}, gamepad{};
	archive(ctx.game->characters, ctx.game->state, ctx.game->_events, *ctx.controller, occupied, random, monochrome,
			gamepad);
	for (auto &[id, hero] : ctx.game->characters)
		for (auto &item : hero.inventory.items())
			archive(item._uname, item._regeneration);
	if (!ctx.game->state || !ctx.game->state->level || !exploration_screen(*ctx.controller) ||
		bytes.peek() != std::char_traits<char>::eof())
		throw std::runtime_error{"Invalid exploration checkpoint"};
	ctx.game->post_construct(ctx);
	auto &state{*ctx.game->state};
	// Rebuild indexes from the captured tiles so opened doors and other changes survive.
	state.level->_identify_rooms();
	if (std::ranges::any_of(occupied, [&](auto id) {
			return id >= state.level->room_count();
		}))
		throw std::runtime_error{"Invalid checkpoint room"};
	state._seeded_room_ids = std::move(occupied);
	state._room_encounters_seeded = true;
	std::istringstream generators{random};
	if (!(generators >> ctx.random->_random >> Dice::_random))
		throw std::runtime_error{"Invalid checkpoint random state"};
	ctx.controller->set_monochrome(monochrome);
	ctx.controller->set_gamepad_ui_focus(gamepad);
	ctx.controller->set_game(ctx.game);
	pending_resume = true;
}

auto ExplorationCheckpoint::resuming() -> bool {
	return pending_resume;
}

auto ExplorationCheckpoint::begin(Context &ctx) -> bool {
	if (!pending_resume)
		return false;
	pending_resume = false;
	ctx.controller->set_input_mode(Enums::Input::Mode::ENGINE);
	ctx.ui->close_all_popups();
	ctx.ui->show_notice(ctx.get_string("CHECKPOINT_RESTORED"));
	return true;
}
}
