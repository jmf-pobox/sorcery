#include "common/macro.hpp"
#include "common/types.hpp"
#include "resources/savestore.hpp"
#include <catch2/catch_test_macros.hpp>
#include <catch2/generators/catch_generators.hpp>
#include <catch2/matchers/catch_matchers.hpp>
#include <filesystem>
#include <fstream>
#include <stdexcept>

namespace {
namespace fs = std::filesystem;

struct Scratch {
		const fs::path root{fs::current_path() / ("test-" + Sorcery::GUID())};
		const fs::path game{root / "game.json"};
		const fs::path roster{root / "characters"};
		Scratch() {
			if (!fs::create_directory(root))
				throw std::runtime_error("Could not create exclusive test directory");
		}
		Scratch(const Scratch &) = delete;
		auto operator=(const Scratch &) -> Scratch & = delete;
		~Scratch() {
			std::error_code ignored;
			fs::remove_all(root, ignored);
		}
};

// Independent of the current writer: changing a persisted field must not silently change the fixture.
const std::string version_one = R"({"game":{"version":1,"id":1,"key":"legacy","status":"OK",
"started":1000,"last_played":2000,"data":"original"}})";

const std::string version_two = R"({"game":{"version":2,"id":1,"key":"legacy","status":"OK",
"started":1000,"last_played":2000,"data":"original"}})";

const std::string version_three = R"({"game":{"version":3,"id":1,"key":"legacy","status":"OK",
"started":1000,"last_played":2000,"data":"original"}})";

const std::string version_four = R"({"game":{"version":4,"id":1,"key":"legacy","status":"OK",
"started":1000,"last_played":2000,"data":"original"}})";

TEST_CASE_METHOD(Scratch, "Reject earlier saves without modifying them", "[persistence]") {
	const int version = GENERATE(1, 2, 3);
	const auto &original{version == 1 ? version_one : version == 2 ? version_two : version_three};
	std::ofstream{game, std::ios::binary} << original;
	Sorcery::SaveStore store{game, roster};
	const auto message{"Incompatible saved game version " + std::to_string(version) +
					   ".\nSaved game version 4 needed."};
	REQUIRE_THROWS_WITH(store.load_game_state(), message);
	REQUIRE_THROWS_AS(store.save_game_state(1, "legacy", "replacement"), std::runtime_error);
	std::ifstream input{game, std::ios::binary};
	const std::string bytes{std::istreambuf_iterator<char>{input}, {}};
	REQUIRE(bytes == original);
}

TEST_CASE_METHOD(Scratch, "Read a version-four envelope and update it without losing identity", "[persistence]") {
	std::ofstream{game} << version_four;
	Sorcery::SaveStore store{game, roster};
	const auto before = store.load_game_state();
	REQUIRE(before);
	REQUIRE(before->data == "original");
	REQUIRE_THROWS_AS(store.save_game_state(2, "legacy", "wrong id"), std::runtime_error);
	REQUIRE_THROWS_AS(store.save_game_state(1, "wrong", "wrong key"), std::runtime_error);
	REQUIRE(store.load_game_state().value().data == "original");
	store.save_game_state(1, "legacy", "updated");
	const auto after = Sorcery::SaveStore{game, roster}.load_game_state();
	REQUIRE(after);
	CHECK(after->data == "updated");
	CHECK(after->key == before->key);
	CHECK(after->start_time == before->start_time);
}

TEST_CASE_METHOD(Scratch, "Damaged or incompatible saves are rejected", "[persistence]") {
	Sorcery::SaveStore store{game, roster};
	REQUIRE_FALSE(store.load_game_state());
	auto record = version_four;
	SECTION("truncated") {
		record.resize(13);
	}
	SECTION("unsupported version") {
		record.replace(record.find(":4"), 2, ":99");
	}
	SECTION("missing identity") {
		record.erase(record.find("legacy"), 6);
	}
	std::ofstream{game} << record;
	REQUIRE_THROWS_AS(store.load_game_state(), std::runtime_error);
	std::ifstream input{game, std::ios::binary};
	const std::string bytes{std::istreambuf_iterator<char>{input}, {}};
	REQUIRE(bytes == record);
}

TEST_CASE_METHOD(Scratch, "A blocked temporary write leaves the previous save readable", "[persistence]") {
	Sorcery::SaveStore store{game, roster};
	const auto id = store.create_game_state("party", "first");
	const fs::path blocked{game.string() + ".tmp"};
	fs::create_directory(blocked);
	std::ofstream{blocked / "occupied"} << "keep";
	REQUIRE_THROWS_AS(store.save_game_state(id, "party", "second"), std::runtime_error);
	REQUIRE(store.load_game_state().value().data == "first");
	fs::remove_all(blocked);
	store.save_game_state(id, "party", "retry");
	REQUIRE(store.load_game_state().value().data == "retry");
	REQUIRE_FALSE(fs::exists(blocked));
}

TEST_CASE_METHOD(Scratch, "Roster changes persist independently and wipe preserves unrelated files", "[persistence]") {
	Sorcery::SaveStore store{game, roster};
	const auto id = store.create_game_state("campaign", "start");
	const auto first = store.add_character(id, "Ada", "mage");
	const auto second = store.add_character(id, "Sam", "priest");
	REQUIRE(first != second);
	REQUIRE(store.update_character(id, first, "Ada", "level two"));
	store.delete_character(id, second);
	Sorcery::SaveStore reopened{game, roster};
	REQUIRE(reopened.get_character_ids(id) == std::vector<unsigned int>{first});
	REQUIRE(reopened.get_character(id, first) == "level two");
	std::ofstream{roster / "notes.txt"} << "keep";
	reopened.wipe_data();
	REQUIRE_FALSE(reopened.has_game());
	REQUIRE(reopened.get_character_ids(id).empty());
	REQUIRE(fs::exists(roster / "notes.txt"));
}

TEST_CASE_METHOD(Scratch, "Reject a version-one character without overwriting it", "[persistence]") {
	Sorcery::SaveStore store{game, roster};
	const auto id{store.create_game_state("party", "start")};
	const auto hero{store.add_character(id, "Ada", "mage")};
	const auto path{roster / (std::to_string(hero) + ".json")};
	const auto legacy{std::string{R"({"character":{"version":1,"id":)"} + std::to_string(hero) + R"(,"game_id":)" +
					  std::to_string(id) + R"(,"name":"Ada","status":"OK","created":0,"data":"mage"}})"};
	std::ofstream{path, std::ios::binary} << legacy;
	REQUIRE_THROWS_WITH(store.get_character(id, hero),
						"Unsupported character save version 1 in file: " + path.string());
	REQUIRE_THROWS_AS(store.update_character(id, hero, "Ada", "changed"), std::runtime_error);
	std::ifstream input{path, std::ios::binary};
	const std::string bytes{std::istreambuf_iterator<char>{input}, {}};
	REQUIRE(bytes == legacy);
}

TEST_CASE_METHOD(Scratch, "Reject every truncated prefix without altering the damaged file", "[reliability]") {
	Sorcery::SaveStore store{game, roster};
	for (std::size_t length = 0; length < version_four.size(); ++length) {
		CAPTURE(length);
		const auto prefix = version_four.substr(0, length);
		std::ofstream{game, std::ios::binary} << prefix;
		REQUIRE_THROWS_AS(store.load_game_state(), std::runtime_error);
		std::ifstream input{game, std::ios::binary};
		const std::string bytes{std::istreambuf_iterator<char>{input}, {}};
		REQUIRE(bytes == prefix);
	}
}

TEST_CASE_METHOD(Scratch, "Repeated replacements retain only the latest payload", "[reliability]") {
	Sorcery::SaveStore store{game, roster};
	const auto id = store.create_game_state("cycle", "start");
	for (int cycle = 1; cycle <= 50; ++cycle) {
		CAPTURE(cycle);
		const std::string data = std::to_string(cycle) + std::string(cycle % 2 ? 4096 : 1, 'x');
		store.save_game_state(id, "cycle", data);
		Sorcery::SaveStore reopened{game, roster};
		REQUIRE(reopened.load_game_state().value().data == data);
		REQUIRE_FALSE(fs::exists(game.string() + ".tmp"));
	}
}
}
