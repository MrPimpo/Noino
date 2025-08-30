from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel


class WandInspector(QWidget):
    def __init__(self, wand_data):
        super().__init__()
        self.setWindowTitle("Wand info")
        self.resize(600, 400)

        main_layout = QVBoxLayout()

        wand_label = QLabel(wand_data['id'])
        main_layout.addWidget(wand_label)

        self.setLayout(main_layout)