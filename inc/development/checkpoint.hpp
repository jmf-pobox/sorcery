#pragma once

namespace Sorcery {
struct Context;

class ExplorationCheckpoint {
	public:
		static auto capture(Context &ctx, bool transition_pending) -> void;
		static auto restore(Context &ctx) -> void;
		static auto resuming() -> bool;
		static auto begin(Context &ctx) -> bool;
};
}
