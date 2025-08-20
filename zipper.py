import sys
import os
import zipfile
from datetime import datetime
from PyQt5.QtWidgets import (
    QApplication, QWidget, QLabel, QLineEdit, QPushButton,
    QGridLayout, QFileDialog, QMessageBox, QProgressBar
)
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
