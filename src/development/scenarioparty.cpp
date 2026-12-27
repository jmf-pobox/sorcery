#include "development/scenarioparty.hpp"
#include "core/context.hpp"
#include "development/scenarioloadout.hpp"
#include "game/game.hpp"
#include "resources/savestore.hpp"
#include "types/character/create.hpp"
#include "types/meta.hpp"
#include "types/state.hpp"
#include <algorithm>
#include <array>
#include <format>
#include <json/value.h>
#include <limits>
#include <map>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>

namespace Sorcery {
auto ScenarioCharacter::refresh(Character &hero) -> void {
	// Recalculate attribute bonuses without resetting equipment or extra spell slots.
	using enum Enums::Character::Ability;
	const auto armour{hero.abilities().at(CURRENT_ARMOUR_CLASS)};
	const auto mage{hero.abilities().at(BONUS_MAGE_SPELLS)};
	const auto priest{hero.abilities().at(BONUS_PRIEST_SPELLS)};
	hero.create()._generate_secondary_abil(false, true, false);
	hero[CURRENT_ARMOUR_CLASS] = armour;
	hero[BONUS_MAGE_SPELLS] = mage;
	hero[BONUS_PRIEST_SPELLS] = priest;
}

auto ScenarioCharacter::teach(Character &hero, Enums::Magic::SpellID spell) -> void {
	hero.create()._learn_spell(spell);
}

namespace {
	using namespace Enums::Character;
	constexpr unsigned int party_size{6};

	auto number(const Json::Value &value, const std::string &field, int low, int high) -> int {
		if (!value.isInt() || value.type() == Json::realValue || value.asInt() < low || value.asInt() > high)
			throw std::invalid_argument{"Invalid " + field};
		return value.asInt();
	}

	template <Enum E> auto choice(const Json::Value &row, const std::string &field, E invalid) -> E {
		if (row[field].isString()) {
			const auto result{enum_cast<E>(row[field].asString())};
			if (result.has_value() && *result != invalid)
				return *result;
		}
		throw std::invalid_argument{"Invalid " + field};
	}

	auto set_attributes(Character &hero, const Json::Value &attributes) -> void {
		using enum Attribute;
		constexpr std::array keys{STRENGTH, IQ, PIETY, VITALITY, AGILITY, LUCK};
		if (!attributes.isObject() || attributes.size() != keys.size())
			throw std::invalid_argument{"Expected six attributes"};
		for (const auto key : keys) {
			const std::string name{enum_name(key)};
			hero.attributes()[key] = number(attributes[name], name, 3, 18);
		}
	}

	auto configure(Character &hero, const Json::Value &row) -> void {
		if (!row["name"].isString() || row["name"].asString().empty())
			throw std::invalid_argument{"Missing character name"};
		auto creation{hero.create()};
		creation.set_name(row["name"].asString());
		creation.set_alignment(choice(row, "alignment", Align::NO_ALIGN));
		creation.set_race(choice(row, "race", Race::NO_RACE));
		const auto profession{choice(row, "class", Class::NO_CLASS)};
		set_attributes(hero, row["attributes"]);
		creation.set_possible_classes();
		if (!creation.get_possible_classes().at(profession))
			throw std::invalid_argument{"Attributes or alignment do not permit this class"};
		creation.set_class(profession);
		creation.finalise();
		// Use the native progression tables to derive XP, hit dice and spell slots.
		const auto level{number(row["level"], "level", 1, 12)};
		while (hero.get_level() < level) {
			hero[Ability::CURRENT_XP] = hero.get_next_xp() + 1;
			creation.level_up();
		}
		// Level advancement rolls changes to these values. The fixture describes the final hero.
		set_attributes(hero, row["attributes"]);
		ScenarioCharacter::refresh(hero);
		const auto maximum{number(row["max_hp"], "max_hp", 1, std::numeric_limits<int>::max())};
		hero[Ability::MAX_HP] = maximum;
		const auto status{choice(row, "status", Status::SILENCED)};
		if (status != Status::OK && status != Status::AFRAID && status != Status::ASLEEP && status != Status::HELD &&
			status != Status::DEAD && status != Status::LOST)
			throw std::invalid_argument{"Unsupported starting status"};
		const bool fallen{status == Status::DEAD || status == Status::LOST};
		hero.set_current_hp(number(row["hp"], "hp", fallen ? 0 : 1, fallen ? 0 : maximum));
		hero.set_gold(number(row["gold"], "gold", 0, std::numeric_limits<int>::max()));
		hero.set_status(status);
		if (row.isMember("poison"))
			hero.set_poisoned_rate(number(row["poison"], "poison", 0, fallen ? 0 : std::numeric_limits<int>::max()));
		hero.set_location(Location::PARTY);
		creation.set_stage(Stage::COMPLETED);
	}
}

auto prepare_scenario_party(Context &ctx, Game &game, const Json::Value &scenario,
							const std::function<void()> &start_empty_game) -> void {
	if (!scenario.isObject())
		throw std::invalid_argument{"Expected a scenario object"};
	(void)number(scenario["version"], "version", 1, 1);
	for (const auto &field : scenario.getMemberNames())
		if (field != "version" && field != "party")
			throw std::invalid_argument{"Unsupported scenario field: " + field};
	if (!game.characters.empty() || game.state->party_has_members())
		throw std::invalid_argument{"Scenario requires an empty roster"};
	const auto &party{scenario["party"]};
	if (!party.isArray() || party.size() != party_size)
		throw std::invalid_argument{"Expected six party members"};

	std::vector<unsigned int> order;
	std::map<unsigned int, Character> roster;
	for (const auto &row : party) {
		if (!row.isObject())
			throw std::invalid_argument{"Invalid party member"};
		const auto path{std::format("party[{}]", order.size())};
		const auto id{static_cast<unsigned int>(number(row["id"], path + ".id", 1, party_size))};
		const auto [entry, inserted]{roster.try_emplace(id, &ctx)};
		if (!inserted)
			throw std::invalid_argument{std::format("{}.id: duplicate party member {}", path, id)};
		try {
			configure(entry->second, row);
			prepare_scenario_loadout(ctx, entry->second, row);
		} catch (const std::invalid_argument &error) {
			throw std::invalid_argument{path + "." + error.what()};
		}
		order.push_back(id);
	}

	if (std::ranges::none_of(roster, [](const auto &entry) {
			return entry.second.get_status() == Status::OK;
		}))
		throw std::invalid_argument{"Expected at least one active hero"};

	// SaveStore assigns IDs in insertion order. Write only after validating every hero.
	if (start_empty_game)
		start_empty_game();
	std::vector<unsigned int> written;
	written.reserve(roster.size());
	try {
		for (const auto &[id, hero] : roster) {
			written.push_back(game.save_character(hero));
			if (written.back() != id)
				throw std::runtime_error{"Unexpected character ID in disposable game"};
		}
	} catch (...) {
		// A retry needs the same six IDs. Remove only records created by this attempt.
		for (const auto id : written)
			ctx.saves->delete_character(game.get_id(), id);
		throw;
	}
	game.characters = std::move(roster);
	game.state->set_party(std::move(order));
}
}
