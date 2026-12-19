#pragma once

namespace Sorcery {
class Game;

namespace Handoff {
	auto start_clock() -> void;
	auto set_version(unsigned int version) -> void;
	auto clear_scenario() -> void;
	auto expedition_ready(const Game &game) -> void;
}
}
