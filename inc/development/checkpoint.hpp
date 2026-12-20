#pragma once

union SDL_Event;

namespace Sorcery {
struct Context;

class ExplorationCheckpoint {
	public:
		static auto requested(const SDL_Event &event) -> bool;
		static auto reject(Context &ctx) -> void;
		static auto capture(Context &ctx, bool transition_pending) -> void;
		static auto restore(Context &ctx) -> void;
		static auto resuming() -> bool;
		static auto begin(Context &ctx) -> bool;
};
}
