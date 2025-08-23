import ctypes.wintypes
import json
import sys
import os
from os.path import isdir
from pathlib import Path

from zipper import Zipper

from PyQt5.QtGui import QDesktopServices
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton, QListWidget,
    QVBoxLayout, QHBoxLayout, QGridLayout, QMessageBox, QProgressBar, QStyle
)
from PyQt5.QtCore import Qt, QUrl


def browse_directory(path):
    if os.path.isdir(path):
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))
    else:
        QMessageBox.warning(None, "Invalid Path", "The path does not exist or is not a folder.")


def get_config():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), 'config.json')

import logging

logging.basicConfig(
    filename='logs.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

class Noino(QWidget):
    def __init__(self):
        super().__init__()
        logging.info("Initializing")
        self.setWindowTitle("No i... no")
        self.resize(600, 400)
        self.selected_zip = ''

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

        self.zip_list = QListWidget()
        main_layout.addWidget(self.zip_list)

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
            self.zip_list.addItems(sorted(zip_files))

    def on_zip_selected(self, item):
        self.selected_zip = item.text()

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
        QMessageBox.critical(self, "Error", message)

    def disable_ui(self):
        pass
        # for n in self.layout:
        #     n.setEnabled(False)

    def enable_ui(self):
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
        logging.info("Saving...")

        if skipped < 2:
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
                target = data.get('source_path', '')
                if target == '':
                    logging.info("Target path not found in config. Trying to fill the path automatically...")
                    self.fill_target_path()
                else:
                    logging.info(f"Target loaded as {target}")
                    self.target_input.setText(data.get('target_path', ''))
        else:
            logging.info("No config found. Trying to fill the paths automatically...")
            self.fill_source_path()
            self.fill_target_path()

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
