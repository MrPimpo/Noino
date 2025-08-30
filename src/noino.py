import ctypes.wintypes
import json
import sys
import os
import logging
from os.path import isdir
from pathlib import Path
from zipper import Zipper, read_config_from_zip
from WandInspector import WandInspector

from PyQt5.QtGui import QDesktopServices, QPixmap, QIcon
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton, QListWidget,
    QVBoxLayout, QHBoxLayout, QGridLayout, QMessageBox, QProgressBar, QStyle
)
from PyQt5.QtCore import Qt, QUrl, QSize


def browse_directory(path):
    if os.path.isdir(path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    else:
        QMessageBox.warning(None, "Invalid Path", "The path does not exist or is not a folder.")


def get_config():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')


logging.basicConfig(
    filename='../logs.log',
    filemode='w',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)


def clear_grid_layout(layout):
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget()
        if widget is not None:
            widget.setParent(None)


class Noino(QWidget):
    def __init__(self):
        super().__init__()
        self.wandInspector = None
        logging.info("Initializing")
        self.setWindowTitle("No i... no")
        self.resize(600, 400)
        self.selected_zip = ''
        self.local_low_path = 'none'
        self.inventory = []
        self.perks = []
        self.wands = []
        self.items = []

        # Main layout
        main_layout = QVBoxLayout()

        # Grid layout for path fields
        grid = QGridLayout()

        # Source Path Row
        self.source_label = QLabel("Source Path:")
        self.source_input = QLineEdit()
        self.source_browse = QPushButton("📂")
        self.source_browse.setFixedWidth(30)
        self.source_browse.clicked.connect(self.browse_source)

        grid.addWidget(self.source_label, 0, 0)
        grid.addWidget(self.source_input, 0, 1)
        grid.addWidget(self.source_browse, 0, 2)

        # Target Path Row
        self.target_label = QLabel("Library (Target) Path:")
        self.target_input = QLineEdit()
        self.target_browse = QPushButton("📂")
        self.target_browse.setFixedWidth(30)
        self.target_browse.clicked.connect(self.browse_target)

        grid.addWidget(self.target_label, 1, 0)
        grid.addWidget(self.target_input, 1, 1)
        grid.addWidget(self.target_browse, 1, 2)

        main_layout.addLayout(grid)

        # List of zip files
        label_layout = QHBoxLayout()
        label_layout.addWidget(QLabel("ZIP Files in Library:"))
        self.refresh_button = QPushButton()
        refresh_icon = self.refresh_button.style().standardIcon(QStyle.SP_BrowserReload)
        self.refresh_button.setIcon(refresh_icon)
        self.refresh_button.setToolTip("Refresh")
        label_layout.addWidget(self.refresh_button)
        main_layout.addLayout(label_layout)
        self.refresh_button.setFixedSize(30, 24)

        lists_layout = QHBoxLayout()
        self.zip_list = QListWidget()
        self.zip_list.setFixedWidth(170)
        lists_layout.addWidget(self.zip_list, alignment=Qt.AlignLeft)

        # List of spells in inventory
        inventory_column_wrapper = QWidget()
        # inventory_column_wrapper.setFixedWidth(134)
        inventory_column = QVBoxLayout()
        label_inv_spells = QLabel("Inventory (Spells):")
        label_inv_spells.setFixedHeight(20)
        inventory_column.addWidget(label_inv_spells, alignment=Qt.AlignTop)
        inventory_layout_wrapper = QWidget()
        inventory_layout_wrapper.setFixedWidth(114)
        self.inventory_layout = QGridLayout()
        inventory_layout_wrapper.setLayout(self.inventory_layout)
        inventory_column.addWidget(inventory_layout_wrapper, alignment=Qt.AlignTop)
        inventory_column_wrapper.setLayout(inventory_column)
        lists_layout.addWidget(inventory_column_wrapper, alignment=Qt.AlignLeft)

        # List of spells in quick inventory
        quick_inventory_wrapper = QWidget()
        quick_inventory_column = QVBoxLayout()
        label_q_inv_spells = QLabel("Quick inventory:")
        label_q_inv_spells.setFixedSize(120,20)
        quick_inventory_column.addWidget(label_q_inv_spells, alignment=Qt.AlignTop)
        self.quick_inventory_layout = QVBoxLayout()
        quick_inventory_column.addLayout(self.quick_inventory_layout)
        quick_inventory_wrapper.setLayout(quick_inventory_column)
        lists_layout.addWidget(quick_inventory_wrapper, alignment=Qt.AlignLeft)

        # List of perks
        perks_wrapper = QWidget()
        perks_column = QVBoxLayout()
        label_perks = QLabel("Perks:")
        label_perks.setFixedSize(120, 20)
        perks_column.addWidget(label_perks, alignment=Qt.AlignTop)
        self.perks_layout = QGridLayout()
        perks_column.addLayout(self.perks_layout)
        perks_wrapper.setLayout(perks_column)
        lists_layout.addWidget(perks_wrapper, alignment=Qt.AlignLeft)

        main_layout.addLayout(lists_layout)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        main_layout.addWidget(self.progress_bar)

        # Button layout
        button_layout = QHBoxLayout()
        self.save_button = QPushButton("Create backup")
        self.load_button = QPushButton("Load")
        self.delete_button = QPushButton("Delete")
        self.exit_button = QPushButton("Exit")

        button_layout.addWidget(self.save_button)
        button_layout.addWidget(self.load_button)
        button_layout.addWidget(self.delete_button)
        button_layout.addWidget(self.exit_button)
        main_layout.addLayout(button_layout)

        self.setLayout(main_layout)

        # Connect signals
        self.save_button.clicked.connect(self.backup)
        self.load_button.clicked.connect(self.load_zip)
        self.delete_button.clicked.connect(self.delete_zip)
        self.exit_button.clicked.connect(self.close)
        self.target_input.textChanged.connect(self.refresh_zip_list)
        self.zip_list.itemClicked.connect(self.on_zip_selected)
        self.refresh_button.clicked.connect(self.refresh_zip_list)
        self.layout = main_layout

        self.load_paths()

    def browse_source(self):
        path = self.source_input.text()
        browse_directory(path)

    def browse_target(self):
        path = self.target_input.text()
        browse_directory(path)

    def refresh_zip_list(self):
        """Refresh the ZIP list from the library (target path)."""
        self.zip_list.clear()
        target_path = self.target_input.text()
        if os.path.isdir(target_path):
            zip_files = [f for f in os.listdir(target_path) if f.lower().endswith('.zip')]
            self.zip_list.addItems(sorted(zip_files, reverse=True))

    def open_wand_window(self, wand):
        self.wandInspector = WandInspector(wand)
        self.wandInspector.show()

    def fill_quick_inventory(self):
        clear_grid_layout(self.quick_inventory_layout)

        def set_widget(item, widget:QWidget):
            sprite = QPixmap(item['sprite'])
            identity = item['id']
            widget.setToolTip(item['id'])
            widget.setPixmap(sprite)
            widget.setScaledContents(True)
            widget.setFixedSize(24, 24)
            widget.setStyleSheet("background-color: rgb(55,39,36);")
            # return widget

        # data = self.wands + self.items
        for wand in self.wands:
            btn = QPushButton()
            sprite = QPixmap(wand['sprite'])
            icon = QIcon(sprite)
            btn.setToolTip(wand['id'])
            btn.setIcon(icon)
            btn.setIconSize(QSize(24, 24))
            btn.setFixedSize(26, 26)
            btn.clicked.connect(lambda _, w=wand: self.open_wand_window(w))

            self.quick_inventory_layout.addWidget(btn, alignment=Qt.AlignTop)

        for an_item in self.items:
            label = QLabel()
            set_widget(an_item, label)
            self.quick_inventory_layout.addWidget(label, alignment=Qt.AlignTop)

    def fill_grid_layout(self, layout, columns, data, max_items=30, default_image=r"\data\ui_gfx\inventory\full_inventory_box.png"):
        clear_grid_layout(layout)
        row = 0
        col = 0
        default_image_path = os.path.join(self.local_low_path, default_image)
        if max_items != -1:
            for i in range(max_items):
                sprite = QPixmap(default_image_path)
                label = QLabel()
                label.setToolTip("None")
                label.setPixmap(sprite)
                label.setScaledContents(True)
                label.setFixedSize(24, 24)

                label.setStyleSheet("background-color: rgb(55,39,36);")
                layout.addWidget(label, row, col)

                col += 1
                if col >= columns:
                    col = 0
                    row += 1

        for item in data:
            sprite = QPixmap(item['sprite'])
            label = QLabel()
            label.setToolTip(item['id'])
            label.setPixmap(sprite)
            label.setScaledContents(True)
            label.setFixedSize(24, 24)

            label.setStyleSheet("background-color: rgb(55,39,36);")

            slot = item['slot']
            row = int(slot) // columns
            col = int(slot) % columns
            # print(f"slot {slot} ready to be inserted at [{col},{row}]")
            layout.addWidget(label, row, col)

    def refresh_zip_info(self):
        zip_path = os.path.join(self.target_input.text(), self.selected_zip)
        data = read_config_from_zip(zip_path)

        def populate(source, target):
            target.clear()
            for item in source:
                item['sprite'] = os.path.join(self.local_low_path, item['sprite'])
                target.append(item)

        populate(data['spells'], self.inventory)
        populate(data['perks'], self.perks)
        populate(data['wands'], self.wands)
        populate(data['items'], self.items)

        self.fill_grid_layout(self.inventory_layout,4, self.inventory, max_items=16)
        self.fill_grid_layout(self.perks_layout, 2, self.perks, max_items=-1)
        self.fill_quick_inventory()


    def on_zip_selected(self, item):
        self.selected_zip = item.text()
        logging.info(f"'{item.text()}' file selected")
        self.refresh_zip_info()

    def backup(self):
        source = self.source_input.text()
        target = self.target_input.text()

        if not os.path.isdir(source):
            QMessageBox.warning(self, "Invalid Source", "Please select a valid source directory.")
            return
        if not os.path.isdir(target):
            QMessageBox.warning(self, "Invalid Target", "Please select a valid target directory.")
            return

        self.disable_ui()
        self.thread = Zipper.ZipThread(source, target)
        self.thread.progress.connect(self.progress_bar.setValue)
        self.thread.finished.connect(self.zip_done)
        self.thread.error.connect(self.task_failed)
        self.thread.start()

    def load_zip(self):
        zip_path = os.path.join(self.target_input.text(), self.selected_zip)
        target = self.source_input.text()

        if not os.path.isfile(zip_path) or not zip_path.lower().endswith(".zip"):
            QMessageBox.warning(self, "Invalid ZIP File", "Please select a valid ZIP file.")
            return
        if not os.path.isdir(target):
            QMessageBox.warning(self, "Invalid Target", "Please select a valid target directory.")
            return

        self.disable_ui()
        self.thread = Zipper.UnzipThread(zip_path, target)
        self.thread.progress.connect(self.progress_bar.setValue)
        self.thread.finished.connect(self.unzip_done)
        self.thread.error.connect(self.task_failed)
        self.thread.start()

    def delete_zip(self):
        selected_item = self.zip_list.currentItem()
        if not selected_item:
            QMessageBox.warning(self, "No Selection", "Please select a zip file to delete.")
            return

        target_path = self.target_input.text()
        zip_name = selected_item.text()
        zip_path = os.path.join(target_path, zip_name)

        try:
            os.remove(zip_path)
            QMessageBox.information(self, "Deleted", f"Deleted ZIP: {zip_name}")
            self.refresh_zip_list()
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to delete: {e}")

    def zip_done(self, zip_path):
        self.enable_ui()
        self.progress_bar.setValue(100)
        QMessageBox.information(self, "Done", f"Backup created:\n{zip_path}")
        self.progress_bar.setValue(0)
        self.refresh_zip_list()

    def unzip_done(self, extract_path):
        self.enable_ui()
        self.progress_bar.setValue(100)
        QMessageBox.information(self, "Done", f"Files extracted to:\n{extract_path}")
        self.progress_bar.setValue(0)
        self.refresh_zip_list()

    def task_failed(self, message):
        self.enable_ui()
        self.progress_bar.setValue(0)
        logging.ERROR(f"Error! {message}")
        QMessageBox.critical(self, "Error", message)

    def disable_ui(self):
        logging.info("UI disabled")
        pass
        # for n in self.layout:
        #     n.setEnabled(False)

    def enable_ui(self):
        logging.info("UI enabled")
        pass
        # for n in self.layout:
        #     n.setEnabled(False)

    def save_paths(self):
        skipped = 0
        data = {}
        if self.source_input.text() != '':
            data['source_path'] = self.source_input.text()
        else:
            skipped += 1
            logging.info("Source path empty. Saving to config skipped")
        if self.target_input.text() != '':
            data['target_path'] = self.target_input.text()
        else:
            skipped += 1
            logging.info("Target path empty. Saving to config skipped")
        if self.local_low_path != '' and self.local_low_path != 'none':
            data['local_low'] = self.local_low_path
        else:
            skipped += 1
            logging.info("LocalLow path empty. Saving to config skipped")
        logging.info("Saving...")

        if skipped < 3:
            config_path = get_config()
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=4)
                logging.info(f'Config saved at: "{config_path}"')

    def fill_target_path(self):
        # -------------------- Documents\SavedGames\Noita as target --------------------- #
        def get_windows_folder(folder_id):
            # KNOWNFOLDERID for Documents
            from uuid import UUID
            SHGetKnownFolderPath = ctypes.windll.shell32.SHGetKnownFolderPath
            SHGetKnownFolderPath.argtypes = [ctypes.POINTER(ctypes.c_byte), ctypes.c_uint32, ctypes.c_void_p,
                                             ctypes.POINTER(ctypes.c_wchar_p)]

            folder_id = UUID(folder_id)
            fid = (ctypes.c_byte * 16)(*folder_id.bytes_le)
            path_ptr = ctypes.c_wchar_p()
            if SHGetKnownFolderPath(fid, 0, None, ctypes.byref(path_ptr)) == 0:
                return path_ptr.value
            return None

        # FOLDERID_Documents (GUID)
        documents = Path(get_windows_folder('FDD39AD0-238F-46AF-ADB4-6C85480369C7'))
        target_path = documents / "SavedGames" / "Noita"
        target = str(target_path)
        # target = Path.home() / "Documents" / "SavedGames" / "Noita"
        if isdir(target):
            self.target_input.setText(target)
            logging.info(f"Target path set as: '{target}'")
        else:
            logging.warning(f"Target path: '{target}' is not a valid path")

    def fill_source_path(self):
        # ------------- AppData\LocalLow\Nolla_Games_Noita\save00 as source ------------- #
        source = os.path.join(os.getenv('USERPROFILE'), 'AppData', 'LocalLow', 'Nolla_Games_Noita', "save00")
        if isdir(source):
            self.source_input.setText(source)
            logging.info(f"Source path set as: '{source}'")
        else:
            logging.warning(f"Source path: '{source}' is not a valid path")

    def try_set_local_low_path(self):
        self.local_low_path = os.path.join(os.getenv('USERPROFILE'), 'AppData', 'LocalLow', 'Nolla_Games_Noita')
        if isdir(self.local_low_path):
            logging.info(f"LocalLow path set as: '{self.local_low_path}'")
        else:
            logging.warning(f"LocalLow path: '{self.local_low_path}' is not a valid path")

    def load_paths(self):
        config_path = get_config()
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                source = data.get('source_path', '')
                if source == '':
                    logging.info("Source path not found in config. Trying to fill the path automatically...")
                    self.fill_source_path()
                else:
                    logging.info(f"Source loaded as {source}")
                    self.source_input.setText(source)
                target = data.get('target_path', '')
                if target == '':
                    logging.info("Target path not found in config. Trying to fill the path automatically...")
                    self.fill_target_path()
                else:
                    logging.info(f"Target loaded as {target}")
                    self.target_input.setText(target)
                local_low = data.get('local_low', '')
                if local_low == '':
                    logging.info("LocalLow path not found in config. Trying to fill the path automatically...")
                    self.try_set_local_low_path()
                else:
                    logging.info(f"LocalLow loaded as {local_low}")
                    self.local_low_path = local_low
        else:
            logging.info("No config found. Trying to fill the paths automatically...")
            self.fill_source_path()
            self.fill_target_path()
            self.try_set_local_low_path()

    def closeEvent(self, event):

        reply = QMessageBox.question(
            self,
            'Confirm exit',
            'Are you sure you want to exit the program?',
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No
        )

        if reply == QMessageBox.Yes:
            self.save_paths()
            event.accept()
            logging.info("Program ended.")
        else:
            event.ignore()

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = Noino()
    window.refresh_zip_list()
    window.show()
    sys.exit(app.exec_())
