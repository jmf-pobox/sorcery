#pragma once

#include <functional>
#include <stdexcept>

namespace Sorcery {
struct Context;

namespace Development {
	struct InvalidExpedition : std::runtime_error {
			using std::runtime_error::runtime_error;
	};
	auto start_expedition(Context &ctx, const std::function<void()> &start_empty_game) -> bool;
}
}
