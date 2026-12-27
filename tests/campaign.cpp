#include "core/context.hpp"
#include "core/controller/controller.hpp"
#include "core/controller/inputmode.hpp"
#include "core/controller/menuhandler.hpp"
#include "core/help.hpp"
#include "core/resources.hpp"
#include "development/scenarioparty.hpp"
#include "game/cheat.hpp"
#include "game/game.hpp"
#include "game/spellcasting.hpp"
#include "magic/enum.hpp"
#include "random_fixture.hpp"
#include "resources/itemstore.hpp"
#include "test_assert.hpp"
#include "types/state.hpp"
#include "types/world/level.hpp"
#include "types/world/tile.hpp"
#include <algorithm>
#include <string_view>
#include <utility>

namespace Sorcery::Test {
namespace {

	// Use the game's actual quick-party actions rather than manufacturing serialized characters.
	auto action(Game &game, std::string_view label) -> void {
		const auto actions = game.cheat().actions();
		const auto found = std::ranges::find(actions, label, &Cheat::Action::label);
		require(found != actions.end(), "Unknown campaign setup action");
		game.cheat().execute(*found);
	}

	auto economy(Context &ctx, Game &game) -> void {
		using enum Enums::Items::TypeID;
		const auto party = game.state->get_party_characters();
		action(game, "Give party gold");
		game.pool_party_gold(party.front());
		require(game.characters.at(party.front()).get_gold() == 60000, "Pooling lost gold");
		game.divvy_party_gold();
		for (auto id : party)
			require(game.characters.at(id).get_gold() == 10000, "Incorrect gold distribution");

		auto &hero = game.characters.at(party.front());
		auto &pack = hero.inventory;
		const auto base = hero.get_cur_ac();
		require(pack.equip_item(1), "Could not equip starting armor");
		require(hero.get_cur_ac() < base, "Armor had no effect");
		require(!pack.drop_item(1), "Dropped equipped armor");
		require(pack.unequip_item(1) && hero.get_cur_ac() == base, "Removing armor changed base AC");
		require(pack.drop_item(1), "Could not drop unequipped armor");
		const auto armor = ctx.resources->items->get(LEATHER_ARMOR);
		require(pack.add_type(armor, false, true), "Could not add unusable armor");
		require(!pack.equip_item(2), "Equipped an unusable item");
		require(pack.add_type(armor, true), "Could not add replacement armor");
		pack.items().back().set_cursed(true);
		require(pack.equip_item(3) && pack.has_cursed_and_equipped_items(), "Curse was not active");
		require(!pack.unequip_item(3) && !pack.drop_item(3), "Removed a cursed item");
		action(game, "Give party quest items");
		require(game.party_has_item(KEY_OF_GOLD), "Missing quest key");
		require(game.remove_party_item(KEY_OF_GOLD) && !game.party_has_item(KEY_OF_GOLD), "Key not consumed");
		action(game, "Fill party with unidentified items");
		for (auto id : party)
			require(game.characters.at(id).inventory.is_full(), "Party member did not receive a full pack");
		require(!game.give_party_item(KEY_OF_GOLD), "Inserted an item into a full party");
	}

	auto check_healing(Context &ctx, Game &game, unsigned int priest, unsigned int target) -> void {
		using enum Enums::Character::Status;
		using enum Enums::Magic::SpellID;
		auto &patient{game.characters.at(target)};
		auto &spells{game.spellcasting()};
		auto magic{game.characters.at(priest).magic()};
		const auto maximum{patient.get_max_hp()};
		patient[Enums::Character::Ability::MAX_HP] = 50;
		Random reference;
		for (const auto spell : {DIOS, DIAL, DIALMA}) {
			const auto dice{spell == DIOS ? 1 : (spell == DIAL ? 2 : 3)};
			for (auto seed{0u}; seed < 8; ++seed) {
				RandomFixture::seed(*ctx.random, seed);
				RandomFixture::seed(reference, seed);
				auto expected{1};
				for (auto roll{0}; roll < dice; ++roll)
					expected += static_cast<int>(reference.get(Enums::System::Random::D8));
				magic.replenish_spells();
				patient.set_current_hp(1);
				spells.begin({.spell = spell, .caster_id = priest, .target_id = {}});
				spells.select_party_target(target);
				spells.cancel();
				require(patient.get_current_hp() == expected, "Healing did not roll each d8 independently");
			}
		}
		for (const auto status : {DEAD, ASHES, LOST}) {
			for (const auto spell : {DIOS, DIAL, DIALMA}) {
				patient.set_current_hp(0);
				patient.set_status(status);
				magic.replenish_spells();
				const auto before{magic.priest_current_spellpoints()};
				spells.begin({.spell = spell, .caster_id = priest, .target_id = {}});
				require(spells.select_party_target(target), "Invalid target closed the spell menu");
				require(patient.get_current_hp() == 0 && patient.get_status() == status, "Healed a dead hero");
				require(magic.priest_current_spellpoints() == before, "Invalid healing target cost a spell point");
				patient.set_status(OK);
				patient.set_current_hp(1);
				spells.select_party_target(target);
				require(patient.get_current_hp() > 1, "Could not retry healing on a living target");
				spells.cancel();
			}
		}
		patient[Enums::Character::Ability::MAX_HP] = maximum;
		patient.set_current_hp(maximum);
	}

	auto missing_spell_participants(Game &game, unsigned int priest, unsigned int target) -> void {
		using enum Enums::Magic::SpellID;
		constexpr unsigned int missing{0};
		require(!game.characters.contains(missing), "Expected an unused character ID");
		auto &spells{game.spellcasting()};
		auto magic{game.characters.at(priest).magic()};
		magic.replenish_spells();
		const auto before{magic.priest_current_spellpoints()};
		const auto hp{game.characters.at(target).get_current_hp()};
		for (const auto spell : {DIOS, DIAL, DIALMA}) {
			const auto plan{spells.begin({.spell = spell, .caster_id = priest, .target_id = {}})};
			require(plan.requirement == Magic::CastRequirement::PARTY_MEMBER, "Missing patient selection");
			require(!spells.select_party_target(missing), "Accepted a missing patient");
			spells.cancel();
		}
		// A rejected request must clear the previous priest's pending cast.
		spells.begin({.spell = DIOS, .caster_id = priest, .target_id = {}});
		const auto rejected{spells.begin({.spell = DIOS, .caster_id = missing, .target_id = {}})};
		require(rejected.requirement == Magic::CastRequirement::NONE, "Unknown caster requested a patient");
		require(!spells.select_party_target(target), "Previous cast survived an invalid caster");
		require(magic.priest_current_spellpoints() == before, "Invalid cast spent a spell point");
		require(game.characters.at(target).get_current_hp() == hp, "Invalid cast changed the patient's HP");
		require(!game.characters.contains(missing), "Invalid cast added a character");
	}

	auto field_magic(Game &game, unsigned int priest, unsigned int target) -> void {
		using enum Enums::Magic::SpellID;
		using enum Enums::Character::Status;
		auto &spells = game.spellcasting();
		auto &patient = game.characters.at(target);
		auto magic = game.characters.at(priest).magic();
		const auto cast = [&](Enums::Magic::SpellID spell) {
			magic.replenish_spells();
			const auto plan = spells.begin({.spell = spell, .caster_id = priest, .target_id = {}});
			require(plan.requirement == Magic::CastRequirement::PARTY_MEMBER, "Expected party target selection");
			spells.select_party_target(target);
			spells.cancel();
			require(!spells.select_party_target(target), "Cast remained pending after cancellation");
		};
		for (auto spell : {DIOS, DIAL, DIALMA}) {
			patient.set_current_hp(1);
			cast(spell);
			require(patient.get_current_hp() > 1 && patient.get_current_hp() <= patient.get_max_hp(), "Invalid heal");
		}
		patient.set_status(HELD);
		cast(DIALKO);
		require(patient.get_status() == OK, "DIALKO did not release a held target");
		patient.set_poisoned_rate(3);
		cast(LATUMOFIS);
		require(!patient.is_poisoned(), "LATUMOFIS did not cure poison");
		patient.set_current_hp(1);
		patient.set_poisoned_rate(4);
		cast(MADI);
		require(!patient.is_poisoned() && patient.get_current_hp() == patient.get_max_hp(), "Incomplete MADI heal");
		for (auto spell : {MILWA, LOMILWA, LATUMAPIC, MAPORFIC}) {
			magic.replenish_spells();
			const auto plan = spells.begin({.spell = spell, .caster_id = priest, .target_id = {}});
			require(plan.requirement == Magic::CastRequirement::NONE, "Unexpected target prompt");
			if (spell == MILWA)
				require(game.state->get_lit_turns() >= 16 && game.state->get_lit_turns() <= 30,
						"Invalid light duration");
		}
		require(game.state->get_lit_turns() == 32000, "Long light did not replace short light");
		require(game.state->get_latumapic() && game.state->get_maporifc(), "Missing field protection");
	}

	auto held_caster(Context &ctx, Game &game, unsigned int priest) -> void {
		using enum Enums::Magic::SpellID;
		using enum Enums::Character::Status;
		Controller controller{ctx};
		controller.set_game(&game);
		controller.set_character(Enums::CharacterSlot::INSPECT, priest);
		auto &caster = game.characters.at(priest);
		auto magic = caster.magic();
		ScenarioCharacter::teach(caster, MILWA);
		magic.replenish_spells();
		const auto before = magic.priest_current_spellpoints().at(1);
		const auto light = game.state->get_lit_turns();
		const auto disabled = [&] {
			return controller.menus->item_disabled("spell_menu", 0, std::to_underlying(MILWA));
		};
		for (const auto status : {HELD, DEAD, STONED, ASHES, LOST, ASLEEP, SILENCED}) {
			// Clear the previous condition before applying a less severe one.
			caster.set_status(OK);
			caster.set_status(status);
			require(caster.get_status() == status, "Failed to set the caster's condition");
			game.spellcasting().begin({.spell = MILWA, .caster_id = priest, .target_id = {}});
			require(magic.priest_current_spellpoints().at(1) == before,
					"Incapacitated priest spent a point casting MILWA");
			require(game.state->get_lit_turns() == light, "Incapacitated priest replaced the party's light");
			require(disabled(), "MILWA enabled for an incapacitated priest");
			require(!controller.menus->item_disabled("spell_menu", 1, -1), "Cannot leave the spell menu");
		}
		caster.set_status(OK);
		caster.set_status(AFRAID);
		require(!disabled(), "Fear alone blocked casting");
		caster.set_status(OK);
		require(!disabled(), "MILWA disabled after paralysis ended");
		controller.menus->handle_dynamic("spell_menu", {"MILWA", "Return"}, std::to_underlying(MILWA), 0);
		require(magic.priest_current_spellpoints().at(1) + 1 == before, "Recovered priest could not cast MILWA");
	}

	auto teleport(Game &game, unsigned int mage) -> void {
		using enum Magic::MalorOutcome;
		auto &spells = game.spellcasting();
		const auto check = [&](Magic::MalorDestination offset, Magic::MalorOutcome expected) {
			game.characters.at(mage).magic().replenish_spells();
			const auto plan = spells.begin({.spell = Enums::Magic::SpellID::MALOR, .caster_id = mage, .target_id = {}});
			require(plan.requirement == Magic::CastRequirement::DESTINATION, "Missing destination selector");
			require(spells.resolve_malor(offset) == expected, "Wrong teleport outcome");
			require(spells.take_malor_outcome() == expected, "Lost teleport outcome");
			require(!spells.take_malor_outcome(), "Teleport outcome consumed twice");
			const auto destination = spells.take_malor_teleport();
			require(destination.has_value() == (expected == DUNGEON), "Invalid pending teleport");
			if (destination)
				require(destination->coordinate == Coordinate{0, 0} && destination->depth == -1, "Map did not wrap");
		};
		game.enter_maze();
		check({.down = -1}, CASTLE);
		check({.east = 1, .down = -1}, MOAT);
		check({.down = -2}, MID_AIR);
		check({.down = 9}, BOUNCED);
		check({.down = 10}, INTO_ROCK);
		check({.north = -20, .east = 20}, DUNGEON);
		game.state->level->at(0, 0).set(Enums::Tile::Properties::ANTIMAGIC);
		check({.down = -1}, BLOCKED);
	}

	auto retraining(Context &ctx) -> void {
		using enum Enums::Character::Class;
		using enum Enums::Character::Align;
		for (const auto profession : {FIGHTER, MAGE, PRIEST, THIEF, BISHOP, SAMURAI, LORD, NINJA}) {
			Character candidate{&ctx};
			const auto alignment = profession == THIEF || profession == NINJA ? EVIL : GOOD;
			candidate.create().create_class_alignment(profession, alignment);
			candidate.create().finalise();
			candidate.create().level_up();
			require(candidate.get_level() == 2, "Promotion did not advance level");
			candidate.create().level_down();
			require(candidate.get_level() == 1, "Level drain skipped level one");
			candidate.create().level_down();
			require(candidate.get_status() == Enums::Character::Status::LOST,
					"Level drain at level one did not mark lost");
			candidate.set_gold(600);
			candidate.create().legate(alignment);
			require(candidate.is_legated() && candidate.get_gold() == 500, "Inheritance limit not applied");
			require(candidate.get_status() == Enums::Character::Status::OK, "Heir inherited lost status");
			for (const auto &[attribute, value] : candidate.get_cur_attr())
				require(value >= 3 && value <= 18, "Inherited attribute outside allowed range");
			candidate.grant_xp(100);
			const auto age = candidate.get_age();
			const auto next = profession == MAGE ? PRIEST : MAGE;
			candidate.create().change_class(next);
			require(candidate.get_class() == next && candidate.get_cur_xp() == 0, "Retraining did not reset XP");
			require(candidate.get_age() > age, "Retraining should age the recruit");
		}
	}

	auto rescue(Game &game, const std::vector<unsigned int> &party) -> void {
		using enum Enums::Character::Location;
		game.state->clear_party();
		const Coordinate camp{2, 3};
		for (auto id : party) {
			auto &hero = game.characters.at(id);
			hero.set_location(MAZE);
			hero.coordinate = camp;
			hero.depth = id == party.back() ? -2 : -1;
		}
		game.save_game();
		game.load_game();
		require(game.has_party_in_maze(), "Stranded party missing after reload");
		game.restart_maze(party.front());
		require(game.state->get_party_size() == 5, "Rescue mixed two different dungeon levels");
		require(game.state->get_player_pos() == camp && game.state->get_depth() == -1, "Wrong resume location");
		require(game.characters.at(party.back()).get_location() == MAZE, "Distant character was rescued");
		game.move_party_to_tavern();
		game.restart_maze(party.back());
		require(game.state->get_party_size() == 1 && game.state->get_depth() == -2, "Second rescue failed");
		game.move_party_to_tavern();
		require(!game.has_party_in_maze(), "Rescued party still stranded");
	}

	auto controls() -> void {
		using enum Enums::Input::Mode;
		for (const auto mode : {MENU, CONFIRMATION, NOTIFICATION, ENGINE, OPTION, ALLOCATE_STATS}) {
			const auto entries = Help::entries(mode);
			require(!entries.empty(), "No help for this control mode");
			for (const auto &entry : entries) {
				const auto glyphs = Help::glyphs(entry.control);
				require(!entry.string_key.empty() && !glyphs.empty(), "Help row missing text or controls");
				require(glyphs.size() <= Help::MAX_GLYPHS, "Controls overflow help row");
			}
		}
	}

}

auto check_campaign(Context &ctx, Game &game) -> void {
	controls();
	retraining(ctx);
	action(game, "Create random party");
	const auto party = game.state->get_party_characters();
	require(party.size() == 6, "Expected six generated adventurers");
	economy(ctx, game);
	action(game, "Give party XP");
	action(game, "Level up all party members");
	action(game, "Harm party to minimum");
	for (auto id : party) {
		auto &hero = game.characters.at(id);
		require(hero.get_level() == 2, "Unexpected starting level after advancement");
		require(hero.get_current_hp() >= 1 && hero.get_current_hp() <= 4, "Invalid party damage");
		for (int i = 2; i < 21; ++i)
			hero.create().level_up();
	}
	action(game, "Kill party");
	require(game.characters.at(party.front()).get_cure_cost() == 250 * 21, "Unexpected resurrection cost");
	action(game, "Heal party to full");
	missing_spell_participants(game, party.at(3), party.front());
	check_healing(ctx, game, party.at(3), party.front());
	field_magic(game, party.at(3), party.front());
	held_caster(ctx, game, party.at(3));
	teleport(game, party.back());
	game.save_game();
	game.load_game();
	require(game.state->get_party_characters() == party, "Reload changed party order");
	game.move_party_to_tavern();
	require(!game.state->party_has_members(), "Party was not disbanded");
	for (auto id : party)
		require(game.characters.at(id).get_location() == Enums::Character::Location::TAVERN, "Missing tavern member");
	rescue(game, party);
}
}
