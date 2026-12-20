#pragma once

namespace Sorcery {
class Game;

namespace Handoff {
	auto start_clock() -> void;
	auto set_version(unsigned int version) -> void;
	auto clear_scenario() -> void;
	auto expedition_ready(const Game &game) -> void;
	auto captured(const Game &game) -> void;
	auto capture_rejected() -> void;
	auto movement_completed(const Game &game, int movement, bool moved) -> void;
}
}
