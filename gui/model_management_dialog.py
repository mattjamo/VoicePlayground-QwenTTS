import sys
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, 
                               QTableWidgetItem, QPushButton, QLabel, QMessageBox, QHeaderView)
from PySide6.QtCore import Qt, QThread, Signal

class DownloadWorker(QThread):
    finished = Signal(str, bool, str) # model_name, success, error_msg

    def __init__(self, manager, model_name):
        super().__init__()
        self.manager = manager
        self.model_name = model_name

    def run(self):
        try:
            self.manager.download_model(self.model_name)
            self.finished.emit(self.model_name, True, "")
        except Exception as e:
            self.finished.emit(self.model_name, False, str(e))

class ModelManagementDialog(QDialog):
    def __init__(self, model_manager, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Manage Models")
        self.resize(600, 400)
        self.model_manager = model_manager
        
        layout = QVBoxLayout(self)
        
        self.table = QTableWidget()
        self.table.setColumnCount(3)
        self.table.setHorizontalHeaderLabels(["Model Name", "Status", "Action"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeToContents)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.table.setSelectionMode(QTableWidget.NoSelection)
        layout.addWidget(self.table)
        
        self.refresh_table()
        
    def refresh_table(self):
        self.table.setRowCount(0)
        status_map = self.model_manager.get_available_models()
        
        for name, downloaded in status_map.items():
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            # Name
            self.table.setItem(row, 0, QTableWidgetItem(name))
            
            # Status
            status_text = "Downloaded" if downloaded else "Not Downloaded"
            self.table.setItem(row, 1, QTableWidgetItem(status_text))
            
            # Action Button
            btn = QPushButton()
            if downloaded:
                btn.setText("Delete")
                btn.setObjectName("DestructiveButton")
                btn.clicked.connect(lambda checked, n=name: self.delete_model(n))
            else:
                btn.setText("Download")
                btn.setObjectName("PrimaryButton")
                btn.clicked.connect(lambda checked, n=name: self.download_model(n))
            
            self.table.setCellWidget(row, 2, btn)

    def download_model(self, model_name):
        # Disable inputs or show progress (basic implementation: block/notify)
        # Ideally we use a worker thread to not freeze UI
        
        # Disable all buttons
        self.set_buttons_enabled(False)
        
        self.worker = DownloadWorker(self.model_manager, model_name)
        self.worker.finished.connect(self.on_download_finished)
        self.worker.start()
        
        self.setWindowTitle(f"Downloading {model_name}...")

    def on_download_finished(self, model_name, success, error_msg):
        self.set_buttons_enabled(True)
        self.setWindowTitle("Manage Models")
        
        if success:
            QMessageBox.information(self, "Success", f"Successfully downloaded {model_name}")
        else:
            QMessageBox.critical(self, "Error", f"Failed to download {model_name}:\n{error_msg}")
            
        self.refresh_table()

    def delete_model(self, model_name):
        reply = QMessageBox.question(self, "Confirm Delete", 
                                   f"Are you sure you want to delete {model_name}?",
                                   QMessageBox.Yes | QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            try:
                self.model_manager.delete_model(model_name)
                self.refresh_table()
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Failed to delete {model_name}:\n{e}")

    def set_buttons_enabled(self, enabled):
        for i in range(self.table.rowCount()):
            widget = self.table.cellWidget(i, 2)
            if widget:
                widget.setEnabled(enabled)
