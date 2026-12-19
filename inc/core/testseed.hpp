#pragma once

#include <charconv>
#include <cstdint>
#include <cstdlib>
#include <optional>
#include <stdexcept>
#include <string_view>

namespace Sorcery {

// Only included by translation units built with SORCERY_GUI_PROBES.
inline auto test_seed() -> std::optional<std::uint32_t> {
	if (!std::getenv("SORCERY_TEST_SESSION") && !std::getenv("SORCERY_EXPEDITION"))
		return std::nullopt;
	const auto *raw = std::getenv("SORCERY_TEST_SEED");
	if (!raw)
		return 12345;
	const std::string_view text{raw};
	std::uint32_t seed{};
	const auto *last = text.data() + text.size();
	const auto [end, error] = std::from_chars(text.data(), last, seed);
	if (error != std::errc{} || end != last)
		throw std::invalid_argument("SORCERY_TEST_SEED must be a decimal uint32");
	return seed;
}

}
