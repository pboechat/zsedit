from __future__ import annotations

import ast
import json
import logging
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from string import Formatter
from unittest.mock import patch

from zsedit.catalog import Catalog
from zsedit.cli import BANNER, LevelFormatter, main
from zsedit.i18n import ARGPARSE_KEYS, SUPPORTED_LANGUAGES
from zsedit.saves import SaveError, add_item, find_saves, repair, write_save
from zsedit.vocabulary import ACTION_NAMES


def sample_save() -> dict:
    return {
        "data": {
            "pre_raid": {
                "stats": {"money": 10.0},
                "Inventory": {
                    "items": [
                        {
                            "item": "sks",
                            "placement": "weapon slot 1",
                            "durability": 45.0,
                        }
                    ]
                },
            },
            "chest": {"chest_0": {"items": []}},
            "general": {
                "player": {
                    "skills": json.dumps(
                        {"mastery_dmr": {"value": 5.0, "value_max": 15.0}}
                    )
                }
            },
        }
    }


class CatalogTests(unittest.TestCase):
    def test_portuguese_alias_and_weapon_metadata(self) -> None:
        catalog = Catalog.bundled()
        self.assertEqual(catalog.resolve("PARAFUSO").id, "screw_nut")
        self.assertEqual(catalog.resolve("lâmpada").id, "bulb")
        self.assertEqual(catalog.resolve("XTU-3 Padrão").id, "armor_loner_3")
        self.assertEqual(catalog.resolve("bulb").display_name("pt_BR"), "Lâmpada")
        self.assertEqual(catalog.resolve("rs 25").weapon["ammo"], "ammo_762x51")
        self.assertGreaterEqual(
            sum("pt_BR" in item.names for item in catalog.items.values()), 950
        )

    def test_catalog_builder_reads_game_translation_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            gamedata = root / "gamedata"
            gamedata.mkdir()
            (gamedata / "barter.json").write_text(
                json.dumps(
                    {
                        "data": {
                            "widget": {"basic": {"name": "Thing", "stack_max": 10}},
                            "special": {
                                "basic": {"name": "item.name.special", "stack_max": 1}
                            },
                        }
                    }
                )
            )
            (gamedata / "alias_map.csv").write_text("Thing,item.name.thing\n")
            for language, names in (
                ("english", ("Thing", "Special Item")),
                ("pt_br", ("Coisa", "Item especial")),
            ):
                folder = root / "languages" / language
                folder.mkdir(parents=True)
                (folder / f"{language}.csv").write_text(
                    "Number,Descriptor,Context,CharLimit,Text\n"
                    f"1,item.name.thing,Item,64,{names[0]}\n"
                    f"2,item.name.special,Item,64,{names[1]}\n"
                )
            output = root / "items.json"
            builder = Path(__file__).resolve().parents[1] / "tools/build_catalog.py"
            subprocess.run(
                [sys.executable, str(builder), str(gamedata), "--output", str(output)],
                check=True,
                capture_output=True,
            )
            records = {
                record["id"]: record for record in json.loads(output.read_text())
            }
            self.assertEqual(records["widget"]["names"]["pt_BR"], "Coisa")
            self.assertEqual(records["special"]["name"], "Special Item")
            self.assertEqual(records["special"]["names"]["pt_BR"], "Item especial")

    def test_catalogues_have_matching_keys(self) -> None:
        root = Path(__file__).resolve().parents[1] / "src/zsedit/locales"
        catalogues = [
            json.loads((root / f"{language}.json").read_text())
            for language in SUPPORTED_LANGUAGES
        ]
        for catalogue in catalogues[1:]:
            self.assertEqual(set(catalogues[0]), set(catalogue))
        self.assertTrue(set(ARGPARSE_KEYS.values()).issubset(catalogues[0]))
        source_root = root.parent
        used_keys = {
            node.args[0].value
            for path in source_root.glob("*.py")
            for node in ast.walk(ast.parse(path.read_text()))
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "tr"
            and node.args
            and isinstance(node.args[0], ast.Constant)
        }
        self.assertTrue(used_keys.issubset(catalogues[0]))
        for key in catalogues[0]:
            fields = [
                {name for _, name, _, _ in Formatter().parse(catalogue[key]) if name}
                for catalogue in catalogues
            ]
            for translated_fields in fields[1:]:
                self.assertEqual(fields[0], translated_fields, key)
        for language in SUPPORTED_LANGUAGES:
            self.assertEqual(set(ACTION_NAMES["en_GB"]), set(ACTION_NAMES[language]))


class LocalisationTests(unittest.TestCase):
    def test_default_english_and_portuguese_help(self) -> None:
        for language, expected, hidden in (
            ("en_GB", "add_item", "adicionar_item"),
            ("pt_BR", "adicionar_item", "add_item"),
        ):
            with self.subTest(language=language):
                stdout = StringIO()
                with redirect_stdout(stdout), self.assertRaises(SystemExit) as stopped:
                    main(["--language", language, "--help"])
                self.assertEqual(stopped.exception.code, 0)
                output = stdout.getvalue()
                self.assertIn(expected, output)
                self.assertNotIn(f"    {hidden} ", output)
                self.assertIn(BANNER.splitlines()[0], output)

    def test_portuguese_quantity_error_uses_logging_format(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            path.write_text(json.dumps(sample_save()))
            stderr = StringIO()
            with (
                redirect_stderr(stderr),
                patch("zsedit.cli.running_game", return_value=False),
            ):
                code = main(
                    [
                        "--language",
                        "pt_BR",
                        "adicionar_item",
                        "parafuso",
                        "abc",
                        "--save-file",
                        str(path),
                    ]
                )
            self.assertEqual(code, 2)
            self.assertIn("Quantidade inválida", stderr.getvalue())
            self.assertIn("[ERROR] - Erro:", stderr.getvalue())

    def test_formatter_colours_only_when_enabled(self) -> None:
        record = logging.LogRecord("zsedit", logging.INFO, "", 0, "hello", (), None)
        self.assertIn("\x1b[32mINFO\x1b[0m", LevelFormatter(colour=True).format(record))
        self.assertNotIn("\x1b[", LevelFormatter(colour=False).format(record))

    def test_language_option_after_action(self) -> None:
        stdout = StringIO()
        with redirect_stdout(stdout):
            self.assertEqual(
                main(["listar_itens", "lampada", "--language", "pt_BR"]), 0
            )
        self.assertIn("máx=1", stdout.getvalue())
        self.assertIn("Lâmpada", stdout.getvalue())

    def test_item_error_is_localised(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            path.write_text(json.dumps(sample_save()))
            stderr = StringIO()
            with (
                redirect_stderr(stderr),
                patch("zsedit.cli.running_game", return_value=False),
            ):
                code = main(
                    [
                        "--language",
                        "pt_BR",
                        "adicionar_item",
                        "item_inexistente",
                        "1",
                        "--save-file",
                        str(path),
                    ]
                )
            self.assertEqual(code, 2)
            self.assertIn("Item desconhecido", stderr.getvalue())


class SaveTests(unittest.TestCase):
    def test_backup_rotation_uses_filename_dates_and_preserves_other_files(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            path.write_text(json.dumps(sample_save()))
            older = path.with_name(path.name + ".backup-20200101-000000-000000.bak")
            newer = path.with_name(path.name + ".backup-20210101-000000-000000.bak")
            manual = path.with_name(path.name + ".before-edit.bak")
            other = path.with_name(
                "save_shared_2.dat.backup-20200101-000000-000000.bak"
            )
            for file in (newer, manual, other, older):
                file.write_text("backup")
            backup = write_save(path, sample_save(), backup_limit=2)
            self.assertTrue(backup.exists())
            self.assertTrue(newer.exists())
            self.assertFalse(older.exists())
            self.assertTrue(manual.exists())
            self.assertTrue(other.exists())

    def test_backup_rotation_disabled_and_failed_write_keeps_history(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            path.write_text(json.dumps(sample_save()))
            old = write_save(path, sample_save(), backup_limit=0)
            write_save(path, sample_save(), backup_limit=0)
            self.assertEqual(len(list(path.parent.glob("*.bak"))), 2)
            with patch("zsedit.saves.os.replace", side_effect=OSError("write failed")):
                with self.assertRaises(SaveError):
                    write_save(path, sample_save(), backup_limit=1)
            self.assertTrue(old.exists())
            self.assertEqual(len(list(path.parent.glob("*.bak"))), 3)

    def test_backup_limit_option_before_and_after_action(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            path.write_text(json.dumps(sample_save()))
            with patch("zsedit.cli.running_game", return_value=False):
                for options in (
                    ["--backup-limit", "1", "set_money", "50"],
                    ["set_money", "60", "--limite-backups", "1"],
                ):
                    self.assertEqual(main([*options, "--save-file", str(path)]), 0)
            self.assertEqual(len(list(path.parent.glob("*.bak"))), 1)

    def test_repair_all_saves_status_changes_when_gear_is_healthy(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            save = sample_save()
            pre_raid = save["data"]["pre_raid"]
            pre_raid["Inventory"]["items"][0]["durability"] = 100.0
            pre_raid["player"] = {
                "hp": 25.0,
                "hp_max": 110.0,
                "energy": 35.0,
                "thirst": 45.0,
                "radiation": 30.0,
            }
            path.write_text(json.dumps(save))
            stdout = StringIO()
            with (
                redirect_stdout(stdout),
                patch("zsedit.cli.running_game", return_value=False),
            ):
                self.assertEqual(main(["repair", "all", "--save-file", str(path)]), 0)
            player = json.loads(path.read_text())["data"]["pre_raid"]["player"]
            self.assertEqual(player["hp"], 110.0)
            self.assertEqual(player["energy"], 100.0)
            self.assertEqual(player["thirst"], 100.0)
            self.assertEqual(player["radiation"], 0.0)
            self.assertIn("health, hunger, thirst", stdout.getvalue())
            self.assertEqual(len(list(path.parent.glob("*.bak"))), 1)

    def test_radiation_target_only_clears_radiation(self) -> None:
        save = sample_save()
        player = {"hp": 25.0, "energy": 35.0, "thirst": 45.0, "radiation": 30.0}
        save["data"]["pre_raid"]["player"] = player
        self.assertEqual(repair(save, "radiation"), ["radiation"])
        self.assertEqual(
            player, {"hp": 25.0, "energy": 35.0, "thirst": 45.0, "radiation": 0.0}
        )
        self.assertEqual(repair(save, "radiation"), [])

    def test_discovers_proton_save(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {}, clear=True),
        ):
            home = Path(directory)
            path = (
                home
                / ".steam/debian-installation/steamapps/compatdata/1782120/pfx"
                / "drive_c/users/steamuser/AppData/Local/ZERO_Sievert/123"
                / "save_shared_1.dat"
            )
            path.parent.mkdir(parents=True)
            path.write_text("{}")
            self.assertEqual(find_saves(home), [path])

    def test_local_save_precedes_newer_cloud_copy(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.dict("os.environ", {}, clear=True),
        ):
            home = Path(directory)
            steam = home / ".steam/debian-installation"
            local = (
                steam
                / "steamapps/compatdata/1782120/pfx/drive_c/users/steamuser"
                / "AppData/Local/ZERO_Sievert/123/save_shared_1.dat"
            )
            cloud = steam / "userdata/123/1782120/remote/save_shared_1.dat"
            for path in (local, cloud):
                path.parent.mkdir(parents=True)
                path.write_text("{}")
            self.assertEqual(find_saves(home), [local, cloud])

    def test_add_item_alias_splits_stacks_and_backs_up(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            original = json.dumps(sample_save())
            path.write_text(original)
            code = main(
                [
                    "adicionar_item",
                    "parafuso",
                    "17",
                    "--storage",
                    "bau",
                    "--save-file",
                    str(path),
                ]
            )
            self.assertEqual(code, 0)
            items = json.loads(path.read_text())["data"]["chest"]["chest_0"]["items"]
            self.assertEqual([item["quantity"] for item in items], [15.0, 2.0])
            backups = list(path.parent.glob("save_shared_1.dat.backup-*.bak"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(), original)

    def test_multiple_item_pairs_use_one_backup(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            original = json.dumps(sample_save())
            path.write_text(original)
            code = main(
                [
                    "--language",
                    "pt_BR",
                    "adicionar_item",
                    "parafuso",
                    "17",
                    "lampada",
                    "2",
                    "--armazenamento",
                    "bau",
                    "--save-file",
                    str(path),
                ]
            )
            self.assertEqual(code, 0)
            items = json.loads(path.read_text())["data"]["chest"]["chest_0"]["items"]
            self.assertEqual(
                sum(item["quantity"] for item in items if item["item"] == "screw_nut"),
                17,
            )
            self.assertEqual(
                sum(item["quantity"] for item in items if item["item"] == "bulb"), 2
            )
            backups = list(path.parent.glob("save_shared_1.dat.backup-*.bak"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(), original)

    def test_invalid_second_pair_does_not_change_save(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            original = json.dumps(sample_save())
            path.write_text(original)
            with patch("zsedit.cli.running_game", return_value=False):
                self.assertEqual(
                    main(
                        [
                            "add_item",
                            "pillow",
                            "1",
                            "bulb",
                            "bad",
                            "--save-file",
                            str(path),
                        ]
                    ),
                    2,
                )
            self.assertEqual(path.read_text(), original)
            self.assertFalse(list(path.parent.glob("*.bak")))

    def test_odd_number_of_item_arguments_does_not_change_save(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            original = json.dumps(sample_save())
            path.write_text(original)
            with patch("zsedit.cli.running_game", return_value=False):
                self.assertEqual(
                    main(["add_item", "pillow", "1", "bulb", "--save-file", str(path)]),
                    2,
                )
            self.assertEqual(path.read_text(), original)
            self.assertFalse(list(path.parent.glob("*.bak")))

    def test_full_chest_rejects_item_without_editing_save(self) -> None:
        save = sample_save()
        save["data"]["chest"]["chest_0"]["items"] = [
            {
                "item": "nail",
                "placement": "other inventory",
                "x": float(x * 16),
                "y": float(y * 16),
            }
            for y in range(11)
            for x in range(8)
        ]
        with self.assertRaises(SaveError):
            add_item(save, "pillow", 1, 1, "chest")

    def test_existing_stack_is_filled_before_new_slot(self) -> None:
        save = sample_save()
        items = save["data"]["chest"]["chest_0"]["items"]
        items.append(
            {
                "item": "screw_nut",
                "placement": "other inventory",
                "quantity": 13.0,
                "x": 0.0,
                "y": 0.0,
            }
        )
        add_item(save, "screw_nut", 4, 15, "chest")
        self.assertEqual([item["quantity"] for item in items], [15.0, 2.0])
        self.assertEqual((items[1]["x"], items[1]["y"]), (16.5, 0.5))

    def test_concurrent_change_is_not_overwritten(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            path.write_text("original")
            with self.assertRaises(SaveError):
                write_save(path, sample_save(), expected_original=b"older version")
            self.assertEqual(path.read_text(), "original")
            self.assertFalse(list(path.parent.glob("*.bak")))

    def test_skill_and_repair_actions_in_portuguese(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "save_shared_1.dat"
            path.write_text(json.dumps(sample_save()))
            self.assertEqual(
                main(["--save-file", str(path), "definir_habilidade", "dmr", "8"]),
                0,
            )
            self.assertEqual(main(["reparar", "armas", "--save-file", str(path)]), 0)
            data = json.loads(path.read_text())["data"]
            self.assertEqual(
                data["pre_raid"]["Inventory"]["items"][0]["durability"], 100
            )
            self.assertEqual(
                json.loads(data["general"]["player"]["skills"])["mastery_dmr"]["value"],
                8,
            )


if __name__ == "__main__":
    unittest.main()
