#include "core/context.hpp"
#include "core/controller/controller.hpp"
#include "engine/chest.hpp"
#include "game/game.hpp"
#include "random_fixture.hpp"
#include "test_assert.hpp"
#include "types/state.hpp"
#include <algorithm>
#include <set>

namespace Sorcery::Test {
using Trap = Enums::Traps::Type;
using Result = Enums::Chests::Result;
using Stage = Enums::Chests::State;
using Ability = Enums::Character::Ability;
using Status = Enums::Character::Status;
using Class = Enums::Character::Class;

// Drive the same decisions as the SDL loop, with the production party and a disposable save.
struct ChestFixture {
		Context &ctx;
		Game &game;
		Chest chest;
		Controller controller;

		ChestFixture(Context &context, Game &session)
			: ctx{context},
			  game{session},
			  chest{ctx},
			  controller{ctx} {
			ctx.controller = &controller;
			controller.set_game(&game);
			unsigned id = 0;
			for (auto role :
				 {Class::THIEF, Class::MAGE, Class::PRIEST, Class::BISHOP, Class::SAMURAI, Class::FIGHTER}) {
				auto &hero = game.characters.try_emplace(++id, &ctx).first->second;
				hero.create().create_class_alignment(role, Enums::Character::Align::GOOD);
				hero.create().finalise();
				hero[Ability::RESISTANCE_VS_POISON_GAS_TRAP] = 0;
				hero[Ability::RESISTANCE_VS_MAGE_PRIEST_TRAP] = 0;
				game.state->add_character_to_party(id);
			}
			game.state->set_depth(-1);
		}

		auto reset(Trap trap) -> void {
			chest._initialise();
			chest._reward = RewardResult{.reward_id = 7, .gold = 90};
			chest._state.actual_trap = trap;
			for (auto &[id, hero] : game.characters) {
				hero.set_status(Status::OK);
				hero[Ability::MAX_HP] = 30;
				hero.set_current_hp(30);
				hero.set_poisoned_rate(0);
			}
		}

		auto inspection() -> void {
			reset(Trap::POISON_NEEDLE);
			auto &hero = game.characters.at(1);
			hero[Ability::IDENTIFY_TRAP] = 100;
			chest._inspect(1);
			require(chest._state.result == ctx.get_string("CHEST_POISON_NEEDLE"), "Wrong inspection report");
			chest._inspect(1);
			require(chest._state.result.ends_with(ctx.get_string("CHEST_ALREADY_INSPECTED")), "Inspected twice");
			require(!chest.take_reward(), "Inspection paid treasure");
			hero[Ability::IDENTIFY_TRAP] = 0;
			hero.attributes()[Enums::Character::Attribute::AGILITY] = 15;
			bool triggered = false, missed = false;
			for (unsigned seed = 0; seed < 100 && !(triggered && missed); ++seed) {
				reset(Trap::POISON_NEEDLE);
				RandomFixture::seed(*ctx.random, seed);
				chest._inspect(1);
				triggered |= hero.is_poisoned() && chest._state.state == Stage::DONE;
				missed |= !hero.is_poisoned() && chest._state.state == Stage::MENU && !chest._state.result.empty();
			}
			require(triggered && missed, "Failed inspections did not exercise both outcomes");
		}

		auto calfo() -> void {
			reset(Trap::ALARM);
			auto &priest = game.characters.at(3);
			for (int i = 0; i < 6; ++i)
				priest.create().level_up();
			priest.magic().replenish_spells();
			const auto uses = priest.magic().get_calfo_uses_left();
			require(uses > 0, "Fixture priest cannot cast CALFO");
			for (int left = uses; left > 0; --left) {
				chest._cast_calfo(3);
				require(priest.magic().get_calfo_uses_left() == left - 1,
						"CALFO did not spend exactly one spell point");
				require(!chest._state.result.empty() && !chest.take_reward(), "CALFO should only report a trap");
			}
			reset(Trap::ALARM);
			chest._cast_calfo(3);
			require(chest._state.result.empty() && chest._state.state == Stage::MENU, "Cast CALFO with no points");
		}

		auto disarming() -> void {
			auto &hero = game.characters.at(1);
			hero[Ability::CURRENT_LEVEL] = 21;
			reset(Trap::POISON_NEEDLE);
			chest._state.actor = 1;
			controller.set_selected("chest_trap_selection", 0);
			chest._process_trap_action();
			require(!hero.is_poisoned() && chest.take_reward().has_value(), "Skilled thief failed a guaranteed disarm");
			reset(Trap::POISON_NEEDLE);
			chest._disarm(1, Trap::ALARM);
			require(hero.is_poisoned() && chest._state.state == Stage::DONE, "Wrong guess missed actual trap");
			auto &fighter = game.characters.at(6);
			fighter[Ability::CURRENT_LEVEL] = 1;
			fighter.attributes()[Enums::Character::Attribute::AGILITY] = 10;
			bool retry = false, triggered = false;
			for (unsigned seed = 0; seed < 100 && !(retry && triggered); ++seed) {
				reset(Trap::STUNNER);
				RandomFixture::seed(*ctx.random, seed);
				chest._disarm(6, Trap::STUNNER);
				retry |= chest._state.state == Stage::MENU && !chest.take_reward();
				triggered |= chest._state.state == Stage::DONE && fighter.get_status() == Status::HELD;
			}
			require(retry && triggered, "Missing failed disarm outcome");
		}

		auto effects() -> void {
			using enum Enums::Traps::Type;
			auto &hero = game.characters.at(1);
			reset(NONE);
			require(!chest.take_reward(), "Unopened chest paid out");
			chest._open(1);
			const auto treasure = chest.take_reward();
			require(treasure && treasure->gold == 90 && !chest.take_reward(), "Chest must pay out exactly once");
			reset(POISON_NEEDLE);
			hero.set_poisoned_rate(2);
			chest._trigger_trap(1);
			require(hero.get_poisoned_rate() == 3, "Needle did not add to existing poison");
			reset(GAS_BOMB);
			hero.set_status(Status::DEAD);
			chest._trigger_trap(1);
			require(!hero.is_poisoned() && game.characters.at(6).is_poisoned(), "Gas target mismatch");
			reset(CROSSBOW_BOLT);
			chest._trigger_trap(1);
			require(hero.get_current_hp() >= 22 && hero.get_current_hp() < 30, "Incorrect single-target damage");
			for (auto trap : {EXPLODING_BOX, SPLINTERS, BLADES}) {
				reset(trap);
				hero.set_status(Status::DEAD);
				for (unsigned round = 0; round < 12; ++round)
					chest._trigger_trap(1);
				require(hero.get_current_hp() == 30, "Dead member took damage");
				require(std::ranges::any_of(game.characters,
											[](const auto &entry) {
												return entry.second.get_current_hp() < 30;
											}),
						"Party trap did no damage");
			}
			for (auto trap : {MAGE_BLASTER, PRIEST_BLASTER}) {
				reset(trap);
				chest._trigger_trap(1);
				chest._trigger_trap(1);
				require(game.characters.at(trap == MAGE_BLASTER ? 2 : 3).get_status() == Status::STONED,
						"Repeated effect did not petrify");
				require(game.characters.at(trap == MAGE_BLASTER ? 5 : 4).get_status() == Status::HELD,
						"Secondary class should only be held");
				require(hero.get_status() == Status::OK, "Unrelated class affected");
			}
			for (auto trap : {ALARM, TELEPORTER}) {
				reset(trap);
				chest._disarm(1, NONE);
				require(chest._state.completion == (trap == ALARM ? Result::ALARMED : Result::TELEPORTED),
						"Wrong engine result");
				require(!chest.take_reward(), "Unresolved encounter paid out");
			}
		}

		auto masks() -> void {
			RandomFixture::seed(*ctx.random, 84);
			require(chest._select_trap(0) == Trap::NONE && chest._select_trap(1) == Trap::NONE,
					"Empty mask selected a trap");
			std::set<Trap> seen;
			for (unsigned bit = 1; bit <= 7; ++bit) {
				for (int i = 0; i < 256; ++i) {
					const auto trap = chest._select_trap(1u << bit);
					seen.insert(trap);
					if (trap == Trap::NONE)
						continue;
					const auto id = static_cast<unsigned>(trap);
					const auto expected = id < 3 ? id : (id <= 7 ? 3 : id - 4);
					require(bit == expected, "Trap violated its allowed mask");
				}
			}
			require(seen.size() == 12, "Did not exercise every trap type");
		}
};

auto check_chests(Context &ctx, Game &game) -> void {
	ChestFixture fixture{ctx, game};
	fixture.masks();
	fixture.inspection();
	fixture.disarming();
	fixture.effects();
	fixture.calfo();
}
}
