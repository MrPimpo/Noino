import logging
import sys
import os
import zipfile
from datetime import datetime
import xml.etree.ElementTree as ET
from pathlib import Path

from PyQt5.QtCore import Qt, QThread, pyqtSignal

class Zipper:
    class ZipThread(QThread):
        progress = pyqtSignal(int)
        finished = pyqtSignal(str)
        error = pyqtSignal(str)

        def __init__(self, source, target):
            super().__init__()
            self.source = source
            self.target = target

        def run(self):
            try:
                timestamp = datetime.now().strftime("backup-%y-%m-%d_%H-%M-%S.zip")
                backup_path = os.path.join(self.target, timestamp)

                all_files = []
                for root, _, files in os.walk(self.source):
                    for file in files:
                        all_files.append(os.path.join(root, file))

                total_files = len(all_files)
                if total_files == 0:
                    self.error.emit("No files to compress.")
                    return

                with zipfile.ZipFile(backup_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                    for i, file_path in enumerate(all_files, start=1):
                        arcname = os.path.relpath(file_path, start=self.source)
                        zipf.write(file_path, arcname)
                        self.progress.emit(int((i / total_files) * 100))

                self.finished.emit(backup_path)
            except Exception as e:
                self.error.emit(str(e))


    class UnzipThread(QThread):
        progress = pyqtSignal(int)
        finished = pyqtSignal(str)
        error = pyqtSignal(str)

        def __init__(self, zip_path, extract_to):
            super().__init__()
            self.zip_path = zip_path
            self.extract_to = extract_to

        def run(self):
            try:
                if not zipfile.is_zipfile(self.zip_path):
                    self.error.emit("The selected file is not a valid ZIP archive.")
                    return

                with zipfile.ZipFile(self.zip_path, 'r') as zipf:
                    file_list = zipf.namelist()
                    total = len(file_list)

                    if total == 0:
                        self.error.emit("The ZIP file is empty.")
                        return

                    for i, file in enumerate(file_list, start=1):
                        zipf.extract(file, self.extract_to)
                        self.progress.emit(int((i / total) * 100))

                self.finished.emit(self.extract_to)
            except Exception as e:
                self.error.emit(str(e))

def read_config_from_zip(zip_path):
    spells = []
    perks = []
    wands = []
    items = []
    if not os.path.exists(zip_path):
        print(f"File not found: {zip_path}")
        return None
    try:
        with zipfile.ZipFile(zip_path, 'r') as file:
            print(f"Unzipping '{zip_path}'")
            if 'player.xml' in file.namelist():
                with file.open('player.xml') as xml_file:
                    tree = ET.parse(xml_file)
                    root = tree.getroot()

                    perk_slot = 0
                    if root.attrib.get('name') == "DEBUG_NAME:player":
                        for entity in root.findall('Entity'):
                            print(f"entity name: {entity.attrib.get('name')}")
                            print(f"entity tags: {entity.attrib.get('tags')}")
                            if 'inventory_full' in entity.attrib.get('name'):
                                for item in entity.findall('Entity'):
                                    if 'card_action' in item.attrib.get('tags'):
                                        spell = {}
                                        for item_action_component in item.findall("ItemActionComponent"):
                                            if 'action_id' in item_action_component.attrib:
                                                spell["id"] = item_action_component.attrib.get('action_id')
                                                break
                                        for sprite_component in item.findall("SpriteComponent"):
                                            if 'image_file' in sprite_component.attrib:
                                                spell["sprite"] = Path(sprite_component.attrib.get("image_file"))
                                                break
                                        for item_component in item.findall("ItemComponent"):
                                            if 'inventory_slot.x' in item_component.attrib:
                                                spell["slot"] = item_component.attrib.get("inventory_slot.x")
                                                break
                                        # print(f"Spell found. ID: {spell['id']}, sprite: {spell['sprite']}")
                                        spells.append(spell)
                            if 'perk_entity' in entity.attrib.get('tags'):
                                perk = {}
                                all_good = 0
                                for ui_icon_component in entity.findall("UIIconComponent"):
                                    if 'description' in ui_icon_component.attrib:
                                        perk["id"] = ui_icon_component.attrib.get('description')
                                        # print(f"perk description set as {ui_icon_component.attrib.get('description')}")
                                        all_good += 1
                                    else:
                                        all_good = -1
                                        # print("no perk description found")
                                        break
                                    if 'icon_sprite_file' in ui_icon_component.attrib:
                                        # print(f"perk sprite set as {ui_icon_component.attrib.get('icon_sprite_file')}")
                                        perk["sprite"] = ui_icon_component.attrib.get('icon_sprite_file')
                                        all_good += 1
                                    else:
                                        all_good = -1
                                        # print("no perk sprite found")
                                        break
                                if all_good>0:
                                    # print(f"Perk found. ID: {perk.get('id')}, sprite: {perk.get('sprite')}")
                                    perk['slot'] = perk_slot
                                    perks.append(perk)
                                    perk_slot += 1
                            if 'inventory_quick' in entity.attrib.get('name'):
                                for item in entity.findall('Entity'):
                                    print(f"     item name: {item.attrib.get('name')}")
                                    print(f"     item tags: {item.attrib.get('tags')}")
                                    if "wand" in item.attrib.get('tags'):
                                        wand = {}
                                        wand_spells = []
                                        for ability_component in item.findall("AbilityComponent"):
                                            if 'ui_name' in ability_component.attrib:
                                                wand["id"] = ability_component.attrib.get("ui_name")
                                                break
                                        for sprite_component in item.findall("SpriteComponent"):
                                            if 'image_file' in sprite_component.attrib:
                                                wand["sprite"] = Path(sprite_component.attrib.get("image_file"))
                                                break
                                        for wand_item in item.findall('Entity'):
                                            print(f"        wand item name: {wand_item.attrib.get('name')}")
                                            print(f"        wand item tags: {wand_item.attrib.get('tags')}")
                                            if 'card_action' in wand_item.attrib.get('tags'):
                                                spell = {}
                                                for item_action_component in wand_item.findall("ItemActionComponent"):
                                                    if 'action_id' in item_action_component.attrib:
                                                        spell["id"] = item_action_component.attrib.get('action_id')
                                                        break
                                                for sprite_component in wand_item.findall("SpriteComponent"):
                                                    if 'image_file' in sprite_component.attrib:
                                                        spell["sprite"] = Path(sprite_component.attrib.get("image_file"))
                                                        break
                                                for item_component in wand_item.findall("ItemComponent"):
                                                    if 'inventory_slot.x' in item_component.attrib:
                                                        spell["slot"] = item_component.attrib.get("inventory_slot.x")
                                                        break
                                                # print(f"Spell found. ID: {spell['id']}, sprite: {spell['sprite']}")
                                                wand_spells.append(spell)
                                        for item_component in item.findall("ItemComponent"):
                                            if 'inventory_slot.x' in item_component.attrib:
                                                wand["slot"] = item_component.attrib.get("inventory_slot.x")
                                                break
                                        wand["spells"] = wand_spells
                                        wands.append(wand)
                                    if "item_pickup" in item.attrib.get('tags'):
                                        temp_item = {}
                                        for ability_component in item.findall("AbilityComponent"):
                                            if 'ui_name' in ability_component.attrib:
                                                temp_item["id"] = ability_component.attrib.get("ui_name")
                                                break
                                        for sprite_component in item.findall("SpriteComponent"):
                                            if 'image_file' in sprite_component.attrib:
                                                temp_item["sprite"] = Path(sprite_component.attrib.get("image_file"))
                                                break
                                        for item_component in item.findall("ItemComponent"):
                                            if 'inventory_slot.x' in item_component.attrib:
                                                temp_item["slot"] = item_component.attrib.get("inventory_slot.x")
                                                break
                                        items.append(temp_item)

                    else:
                        print("Player entity not found in the player.xml file")
                        return None
            else:
                print("⚠️ player.xml not found in the zip file.")
                return None
    except zipfile.BadZipFile:
        print("❌ The file is not a valid ZIP archive.")
        return None
    except ET.ParseError:
        print("❌ Failed to parse player.xml.")
        return None
    except Exception as e:
        print(f"Something went wrong: {e} <-- this is all you get")
    result = {
            "spells": spells,
            "perks": perks,
            "wands": wands,
            "items": items
        }
    print(result)
    return result