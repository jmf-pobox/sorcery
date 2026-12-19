#pragma once

namespace Sorcery {
class Game;

namespace Handoff {
	auto start_clock() -> void;
	auto set_version(unsigned int version) -> void;
	auto report(const Game &game) -> void;
}
}
