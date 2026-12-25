#pragma once

#include "core/random.hpp"

namespace Sorcery {
struct RandomFixture {
		static auto seed(Random &random, unsigned int value) -> void {
			random._random.seed(value);
		}
};
}
