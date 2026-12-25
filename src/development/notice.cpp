#include "display/ui/ui.hpp"
#ifdef SORCERY_GUI_PROBES
#include "core/context.hpp"
#include "core/controller/controller.hpp"
#include "core/enum.hpp"
#include "development/handoff.hpp"
#include "display/ui/popupmanager.hpp"
#include "types/meta.hpp"
#include <cstdlib>
#include <iostream>
#endif
#include <chrono>
#include <utility>

namespace Sorcery {
// A checkpoint notice must not replace a queued reward or delay the next action.
auto UI::show_notice(std::string text) -> void {
	_notice = TransientMessage{.text = std::move(text),
							   .expires = std::chrono::steady_clock::now() + std::chrono::seconds{2}};
}

auto UI::_draw_notice() -> void {
	if (!_notice)
		return;
	if (std::chrono::steady_clock::now() >= _notice->expires)
		_notice.reset();
	else
		_draw_transient(*_notice, "##notice", 0.22f); // Leave the camp menu visible.
}

#ifdef SORCERY_GUI_PROBES
auto UI::_trace_frame(Enums::Screen screen) -> void {
	static const bool enabled{std::getenv("SORCERY_TEST_SESSION") != nullptr};
	if (!enabled)
		return;
	static auto previous = std::pair{Enums::Screen::NONE, false};
	const auto current = std::pair{screen, popup_manager->active()};
	if (previous != current) {
		std::cerr << "FRAME " << enum_name(screen) << (current.second ? ":dialog" : "") << '\n';
		previous = current;
	}
	// The arrows change the displayed hero without changing screens.
	static int reported{-1};
	if (screen != Enums::Screen::INSPECT) {
		reported = -1;
		return;
	}
	const auto id{_ctx.controller->get_character(Enums::CharacterSlot::INSPECT)};
	if (id >= 0 && id != reported) {
		Handoff::inspected(*_ctx.game, static_cast<unsigned int>(id));
		reported = id;
	}
}
#endif
}
