#include "development/scenarioloadout.hpp"
#include "core/context.hpp"
#include "core/resources.hpp"
#include "development/scenarioparty.hpp"
#include "magic/enum.hpp"
#include "resources/itemstore.hpp"
#include "resources/spellstore.hpp"
#include "types/character/character.hpp"
#include "types/character/magic.hpp"
#include "types/item/itemtype.hpp"
#include "types/meta.hpp"
#include <format>
#include <json/value.h>
#include <set>
#include <stdexcept>
#include <string>

namespace Sorcery {
namespace {
	using Enums::Magic::SpellID;
	using Enums::Magic::SpellType;

	auto add_gear(const ItemStore &catalog, Character &hero, const Json::Value &items) -> void {
		if (!items.isArray() || items.size() > hero.inventory.get_empty_slots())
			throw std::invalid_argument{"Invalid inventory size"};
		std::set<Enums::Items::Category> equipped;
		for (const auto &entry : items) {
			const auto path{std::format("inventory[{}]: ", hero.inventory.size())};
			if (!entry.isObject() || !entry["type"].isString() || !entry["known"].isBool() ||
				!entry["equipped"].isBool())
				throw std::invalid_argument{path + "Invalid inventory entry"};
			// Sorcery models decay on use, with no charge counter on an item.
			if (entry.isMember("charges"))
				throw std::invalid_argument{path + "Item charges are unsupported"};
			const auto type{enum_cast<Enums::Items::TypeID>(entry["type"].asString())};
			if (!type.has_value() || *type == Enums::Items::TypeID::BROKEN_ITEM)
				throw std::invalid_argument{path + "Unknown item type " + entry["type"].asString()};
			const auto item{catalog.get(*type)};
			const auto known{entry["known"].asBool()};
			const auto usable{catalog.is_usable(*type, hero.get_class(), hero.get_alignment())};
			if (!hero.inventory.add_type(item, usable, known))
				throw std::invalid_argument{"Cannot add item"};
			if (!entry["equipped"].asBool())
				continue;
			if (!known || !equipped.insert(item.get_category()).second ||
				!hero.inventory.equip_item(hero.inventory.size()))
				throw std::invalid_argument{path + "Cannot equip item " + entry["type"].asString()};
		}
	}

	auto learn(const SpellStore &catalog, Character &hero, const Json::Value &names) -> void {
		auto magic{hero.magic()};
		if (!names.isArray())
			throw std::invalid_argument{"Expected known_spells array"};
		std::set<SpellID> selected;
		for (const auto &name : names) {
			if (!name.isString())
				throw std::invalid_argument{"Expected spell name"};
			const auto id{enum_cast<SpellID>(name.asString())};
			if (!id.has_value() || *id == SpellID::NO_SPELL || !selected.insert(*id).second)
				throw std::invalid_argument{"Unknown or duplicate spell"};
			const auto spell{catalog.get(*id)};
			if (!magic.can_cast(spell.type, spell.level))
				throw std::invalid_argument{"Spell exceeds this hero's casting ability"};
		}
		for (const auto &spell : magic.get_spells()) {
			if (selected.contains(spell.id))
				ScenarioCharacter::teach(hero, spell.id);
			else if (spell.known)
				magic.forget_spell(spell.id);
		}
	}

	auto spend(CharacterMagic &magic, SpellType book, const Json::Value &remaining) -> void {
		if (!remaining.isArray() || remaining.size() != 7)
			throw std::invalid_argument{"Expected seven spell point counts"};
		const auto &points{book == SpellType::DIVINE ? magic.priest_current_spellpoints()
													 : magic.mage_current_spellpoints()};
		for (auto level{1u}; level <= 7; ++level) {
			const auto &value{remaining[level - 1]};
			if (!value.isUInt() || value.type() == Json::realValue || value.asUInt() > points.at(level))
				throw std::invalid_argument{std::format("{}[{}]: Invalid remaining spell points (maximum {})",
														book == SpellType::DIVINE ? "divine" : "arcane", level - 1,
														points.at(level))};
			while (points.at(level) > value.asUInt())
				if (!magic.spend_spell_point(book, level))
					throw std::logic_error{"Failed to spend an available point"};
		}
	}
}

auto prepare_scenario_loadout(const Context &ctx, Character &hero, const Json::Value &row) -> void {
	add_gear(*ctx.resources->items, hero, row["inventory"]);
	auto magic{hero.magic()};
	learn(*ctx.resources->spells, hero, row["known_spells"]);
	spend(magic, SpellType::ARCANE, row["arcane"]);
	spend(magic, SpellType::DIVINE, row["divine"]);
}
}
