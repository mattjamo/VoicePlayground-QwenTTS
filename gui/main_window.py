import sys
import os
import soundfile as sf
import sounddevice as sd
from PySide6.QtWidgets import (QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, 
                               QLabel, QComboBox, QPushButton, QTextEdit, 
                               QFileDialog, QGroupBox, QLineEdit, QMessageBox, QProgressBar, QCheckBox)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QAction, QIcon

from gui.styles import DARK_THEME
from gui.model_management_dialog import ModelManagementDialog
from backend.model_manager import QwenModelManager
import torch
import numpy as np
import traceback

class GenerationWorker(QThread):
    finished = Signal(object, int, str) # outputs, sample_rate, error_msg

    def __init__(self, manager, text, stream=False, **kwargs):
        super().__init__()
        self.manager = manager
        self.text = text
        self.stream = stream
        self.kwargs = kwargs

    def run(self):
        try:
            if self.stream:
                # Streaming mode
                stream_result = self.manager.generate(self.text, stream=True, **self.kwargs)
                
                # Qwen might return (generator, sr) or just generator.
                if isinstance(stream_result, tuple):
                    stream_gen, sr = stream_result
                else:
                    stream_gen = stream_result
                    sr = self.manager.get_sample_rate() # Fallback if not returned
                
                # Accumulate for saving later
                full_audio = []
                
                # Setup Stream
                # sounddevice OutputStream
                with sd.OutputStream(samplerate=sr, channels=1, dtype='float32') as audio_stream:
                    for chunk in stream_gen:
                        if isinstance(chunk, torch.Tensor):
                             chunk = chunk.cpu().numpy()
                        elif isinstance(chunk, list):
                             chunk = np.array(chunk)

                        # chunk might be (chunk, sr) if I was wrong, but assumed raw chunk.
                        # float conversion if needed? Qwen output is usually float32.
                        
                        if len(chunk) > 0:
                            # Debug shape
                            print(f"[DEBUG] Streaming Chunk Shape: {chunk.shape}")
                            
                            # Ensure correct shape for (N, 1) or (N,)
                            if chunk.ndim == 2:
                                if chunk.shape[0] == 1:
                                    chunk = chunk.flatten()
                                elif chunk.shape[1] == 1:
                                    pass # Already (N, 1)
                                else:
                                    # Fallback, maybe squeeze or use first channel?
                                    pass
                            
                            # Play
                            audio_stream.write(chunk.astype('float32'))
                            full_audio.append(chunk)

                # Combine full audio
                if full_audio:
                    final_output = np.concatenate(full_audio)
                    self.finished.emit([final_output], sr, "")
                else:
                    self.finished.emit(None, 0, "No audio generated")
                
            else:
                outputs, sr = self.manager.generate(self.text, **self.kwargs)
                self.finished.emit(outputs, sr, "")
        except Exception as e:
            traceback.print_exc()
            self.finished.emit(None, 0, str(e))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("VoicePlayground - QwenTTS")
        self.resize(1000, 700)
        
        # Initialize Backend
        self.model_manager = QwenModelManager(models_dir=os.path.abspath("d:/source/repos/VoicePlayground-QwenTTS/models"))
        
        # Setup UI
        self.central_widget = QWidget()
        self.setCentralWidget(self.central_widget)
        self.main_layout = QVBoxLayout(self.central_widget)
        
        self.setup_header()
        self.setup_model_controls()
        self.setup_dynamic_inputs()
        self.setup_text_input()
        self.setup_footer()
        
        # Apply Styles
        self.setStyleSheet(DARK_THEME)
        
        # Initial State
        self.check_initial_models()

    def setup_header(self):
        header = QHBoxLayout()
        title = QLabel("VoicePlayground - QwenTTS")
        title.setObjectName("HeaderLabel")
        header.addWidget(title)
        
        header.addStretch()
        
        manage_btn = QPushButton("Manage Models")
        manage_btn.clicked.connect(self.open_management_dialog)
        header.addWidget(manage_btn)
        
        self.main_layout.addLayout(header)

        self.setup_server_controls()

    def setup_server_controls(self):
        group = QGroupBox("OpenAI Compatible Server")
        layout = QHBoxLayout()
        
        layout.addWidget(QLabel("Port:"))
        self.port_input = QLineEdit("8000")
        self.port_input.setFixedWidth(60)
        layout.addWidget(self.port_input)
        
        self.server_btn = QPushButton("Start Serving")
        self.server_btn.setObjectName("PrimaryButton")
        self.server_btn.clicked.connect(self.toggle_server)
        layout.addWidget(self.server_btn)
        
        self.server_status = QLabel("Server Stopped")
        layout.addWidget(self.server_status)
        
        layout.addStretch()
        group.setLayout(layout)
        self.main_layout.addWidget(group)

    def setup_model_controls(self):
        group = QGroupBox("Model Selection")
        layout = QHBoxLayout()
        
        layout.addWidget(QLabel("Select Model:"))
        self.model_combo = QComboBox()
        self.model_combo.currentIndexChanged.connect(self.on_model_changed)
        layout.addWidget(self.model_combo)
        
        self.load_btn = QPushButton("Load Model")
        self.load_btn.setObjectName("PrimaryButton")
        self.load_btn.clicked.connect(self.load_current_model)
        layout.addWidget(self.load_btn)

        self.status_label = QLabel("Status: No model loaded")
        layout.addWidget(self.status_label)
        
        group.setLayout(layout)
        self.main_layout.addWidget(group)

    def setup_dynamic_inputs(self):
        self.dynamic_group = QGroupBox("Generation Options")
        self.dynamic_layout = QVBoxLayout()
        self.dynamic_group.setLayout(self.dynamic_layout)
        self.main_layout.addWidget(self.dynamic_group)
        
        # Store widgets to show/hide
        self.input_widgets = {}

    def setup_text_input(self):
        group = QGroupBox("Input Text")
        layout = QVBoxLayout()
        
        self.text_input = QTextEdit()
        self.text_input.setPlaceholderText("Enter text to synthesize here...")
        layout.addWidget(self.text_input)
        
        group.setLayout(layout)
        self.main_layout.addWidget(group, stretch=1)

    def setup_footer(self):
        layout = QHBoxLayout()
        
        self.generate_btn = QPushButton("Generate Audio")
        self.generate_btn.setObjectName("PrimaryButton")
        self.generate_btn.clicked.connect(self.start_generation)
        self.generate_btn.setMinimumHeight(40)
        layout.addWidget(self.generate_btn)
        
        self.autoplay_checkbox = QCheckBox("Auto-play")
        self.autoplay_checkbox.setChecked(False)
        layout.addWidget(self.autoplay_checkbox)

        self.stream_checkbox = QCheckBox("Stream Output")
        self.stream_checkbox.setChecked(False) 
        layout.addWidget(self.stream_checkbox)

        self.play_btn = QPushButton("Play Last Output")
        self.play_btn.clicked.connect(self.play_audio)
        self.play_btn.setEnabled(False)
        layout.addWidget(self.play_btn)
        
        self.save_btn = QPushButton("Save to File")
        self.save_btn.clicked.connect(self.save_audio)
        self.save_btn.setEnabled(False)
        layout.addWidget(self.save_btn)
        
        self.main_layout.addLayout(layout)
        
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.main_layout.addWidget(self.progress_bar)

    def refresh_model_list(self):
        current = self.model_combo.currentText()
        self.model_combo.blockSignals(True)
        self.model_combo.clear()
        
        available = self.model_manager.get_available_models()
        # Filter only downloaded or all? User wanted "unload, delete".
        # Let's show all but maybe format them. Or just show all available.
        # Impl plan says "Dropdown to choose between Loaded models (or prompts to load)"
        # But user wants to try all features. Let's list all known models.
        
        for name in available.keys():
            self.model_combo.addItem(name)
            
        if current:
            index = self.model_combo.findText(current)
            if index >= 0:
                self.model_combo.setCurrentIndex(index)
                
        self.model_combo.blockSignals(False)
        self.update_dynamic_ui() # Ensure UI matches current selection

    def check_initial_models(self):
        self.refresh_model_list()

    def open_management_dialog(self):
        dialog = ModelManagementDialog(self.model_manager, self)
        dialog.exec()
        self.refresh_model_list()

    def on_model_changed(self):
        # When user picks a different item in combo
        self.update_dynamic_ui()
        self.status_label.setText("Status: Model selected (not loaded)")
        self.load_btn.setEnabled(True)
        self.load_btn.setText("Load Model")

    def load_current_model(self):
        model_name = self.model_combo.currentText()
        if not model_name:
            return

        # Check if downloaded
        if not self.model_manager.is_model_downloaded(model_name):
            reply = QMessageBox.question(self, "Download Required", 
                                       f"Model {model_name} is not downloaded. Download now?",
                                       QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                self.open_management_dialog()
            return

        self.status_label.setText(f"Status: Loading {model_name}...")
        self.load_btn.setEnabled(False)
        self.setCursor(Qt.WaitCursor)
        
        # Use a worker or just do it (loading takes time so usually worker, but simplicity first)
        # For responsiveness we should update status then process events
        from PySide6.QtWidgets import QApplication
        QApplication.processEvents()
        
        try:
            self.model_manager.load_model(model_name)
            self.status_label.setText(f"Status: Loaded {model_name}")
            self.load_btn.setText("Reload / Reset")
            self.load_btn.setEnabled(True)
            self.update_dynamic_ui() # To populate speakers if needed
        except Exception as e:
            self.status_label.setText(f"Status: Error loading {model_name}")
            QMessageBox.critical(self, "Error", str(e))
            self.load_btn.setEnabled(True)
        finally:
            self.setCursor(Qt.ArrowCursor)

    def clear_dynamic_layout(self):
        def delete_items(layout):
            if layout is None: return
            while layout.count():
                item = layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
                else:
                    sub_layout = item.layout()
                    if sub_layout is not None:
                        delete_items(sub_layout)
                        sub_layout.deleteLater()
        
        delete_items(self.dynamic_layout)
        self.input_widgets = {}

    def update_dynamic_ui(self):
        self.clear_dynamic_layout()
        model_name = self.model_combo.currentText()
        if not model_name:
            return

        # Add a mode label
        mode_label = QLabel()
        if "Base" in model_name:
             mode_label.setText("Mode: Voice Cloning (Requires Reference Audio)")
        elif "CustomVoice" in model_name:
             mode_label.setText("Mode: Custom Voice (Select Speaker)")
        elif "VoiceDesign" in model_name:
             mode_label.setText("Mode: Voice Design (Describe Voice)")
        mode_label.setStyleSheet("font-weight: bold; color: #007acc; margin-bottom: 10px;")
        self.dynamic_layout.addWidget(mode_label)

        # Common Inputs
        # Language
        lang_layout = QHBoxLayout()
        lang_layout.addWidget(QLabel("Language:"))
        self.input_widgets["language"] = QComboBox()
        # Default Languages known supported by Qwen (can be fetched from manager if loaded)
        default_langs = ["Auto", "Chinese", "English", "Japanese", "Korean", "German", "French", "Russian", "Portuguese", "Spanish", "Italian"]
        self.input_widgets["language"].addItems(default_langs)
        lang_layout.addWidget(self.input_widgets["language"])
        self.dynamic_layout.addLayout(lang_layout)

        if "CustomVoice" in model_name:
            # Speakers
            speaker_layout = QHBoxLayout()
            speaker_layout.addWidget(QLabel("Speaker:"))
            self.input_widgets["speaker"] = QComboBox()
            if self.model_manager.current_model_name == model_name:
                speakers = self.model_manager.get_supported_speakers()
                if speakers:
                    self.input_widgets["speaker"].addItems(speakers)
                else:
                    self.input_widgets["speaker"].addItem("No speakers found")
            else:
                self.input_widgets["speaker"].addItem("Load model to see speakers")
            speaker_layout.addWidget(self.input_widgets["speaker"])
            self.dynamic_layout.addLayout(speaker_layout)
            
            # Instruct
            instruct_layout = QHBoxLayout()
            instruct_layout.addWidget(QLabel("Instruct (Optional):"))
            self.input_widgets["instruct"] = QLineEdit()
            self.input_widgets["instruct"].setPlaceholderText("e.g. 'Speak in a happy tone'")
            instruct_layout.addWidget(self.input_widgets["instruct"])
            self.dynamic_layout.addLayout(instruct_layout)

        elif "VoiceDesign" in model_name:
            # Instruct (Mandatory/Core)
            instruct_layout = QHBoxLayout()
            instruct_layout.addWidget(QLabel("Voice Description:"))
            self.input_widgets["instruct"] = QLineEdit()
            self.input_widgets["instruct"].setPlaceholderText("e.g. 'A young woman with a soft, cheerful voice'")
            instruct_layout.addWidget(self.input_widgets["instruct"])
            self.dynamic_layout.addLayout(instruct_layout)

        elif "Base" in model_name:
            # Voice Cloning inputs
            
            # Ref Audio
            audio_layout = QHBoxLayout()
            audio_layout.addWidget(QLabel("Reference Audio:"))
            self.input_widgets["ref_audio"] = QLineEdit()
            self.input_widgets["ref_audio"].setPlaceholderText("Path to .wav file")
            browse_btn = QPushButton("Browse")
            browse_btn.clicked.connect(lambda: self.browse_file(self.input_widgets["ref_audio"]))
            audio_layout.addWidget(self.input_widgets["ref_audio"])
            audio_layout.addWidget(browse_btn)
            self.dynamic_layout.addLayout(audio_layout)
            
            # Ref Text
            ref_text_layout = QHBoxLayout()
            ref_text_layout.addWidget(QLabel("Reference Text:"))
            self.input_widgets["ref_text"] = QLineEdit()
            self.input_widgets["ref_text"].setPlaceholderText("Transcript of the reference audio")
            browse_text_btn = QPushButton("Browse")
            browse_text_btn.clicked.connect(lambda: self.browse_text_file(self.input_widgets["ref_text"]))
            ref_text_layout.addWidget(self.input_widgets["ref_text"])
            ref_text_layout.addWidget(browse_text_btn)
            self.dynamic_layout.addLayout(ref_text_layout)

    def browse_file(self, line_edit):
        fname, _ = QFileDialog.getOpenFileName(self, "Select Audio File", "", "Audio Files (*.wav *.mp3)")
        if fname:
            line_edit.setText(fname)

    def browse_text_file(self, line_edit):
        fname, _ = QFileDialog.getOpenFileName(self, "Select Text File", "", "Text Files (*.txt);;All Files (*)")
        if fname:
            try:
                with open(fname, 'r', encoding='utf-8') as f:
                    text = f.read().strip()
                line_edit.setText(text)
            except Exception as e:
                QMessageBox.warning(self, "Error", f"Could not read file: {e}")

    def start_generation(self):
        text = self.text_input.toPlainText()
        if not text:
            QMessageBox.warning(self, "Input Required", "Please enter text to synthesize.")
            return

        if not self.model_manager.current_model:
            QMessageBox.warning(self, "Model Required", "Please load a model first.")
            return

        kwargs = {}
        # Collect args from dynamic UI
        if "language" in self.input_widgets:
            kwargs["language"] = self.input_widgets["language"].currentText()
            
        if "speaker" in self.input_widgets:
            kwargs["speaker"] = self.input_widgets["speaker"].currentText()
            
        if "instruct" in self.input_widgets:
            kwargs["instruct"] = self.input_widgets["instruct"].text()
            
        if "ref_audio" in self.input_widgets:
            kwargs["ref_audio"] = self.input_widgets["ref_audio"].text()
            if not os.path.exists(kwargs["ref_audio"]):
                QMessageBox.warning(self, "File Error", "Reference audio file not found.")
                return

        if "ref_text" in self.input_widgets:
            kwargs["ref_text"] = self.input_widgets["ref_text"].text()

        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0) # Indeterminate
        self.generate_btn.setEnabled(False)
        self.status_label.setText("Status: Generating...")
        
        do_stream = self.stream_checkbox.isChecked()
        self.worker = GenerationWorker(self.model_manager, text, stream=do_stream, **kwargs)
        self.worker.finished.connect(self.on_generation_finished)
        self.worker.start()

    def on_generation_finished(self, outputs, sr, error_msg):
        self.progress_bar.setVisible(False)
        self.generate_btn.setEnabled(True)
        
        if error_msg:
            self.status_label.setText("Status: Generation Failed")
            QMessageBox.critical(self, "Error", error_msg)
        else:
            self.status_label.setText("Status: Generation Complete")
            self.last_output = (outputs, sr)
            self.play_btn.setEnabled(True)
            self.save_btn.setEnabled(True)
            try:
                if self.autoplay_checkbox.isChecked():
                    self.play_audio()
            except Exception as e:
                print(f"Auto-play failed: {e}")

    def play_audio(self):
        if hasattr(self, 'last_output'):
            outputs, sr = self.last_output
            # sd.play requires numpy array. outputs[0] is typically numpy array or tensor.
            # Qwen output wavs[0] is usually numpy.
            try:
                # Ensure it's numpy
                data = outputs[0]
                sd.play(data, sr)
            except Exception as e:
                QMessageBox.warning(self, "Playback Error", str(e))

    def save_audio(self):
        if hasattr(self, 'last_output'):
            outputs, sr = self.last_output
            fname, _ = QFileDialog.getSaveFileName(self, "Save Audio", "output.wav", "WAV Files (*.wav)")
            if fname:
                try:
                    sf.write(fname, outputs[0], sr)
                    QMessageBox.information(self, "Success", f"Saved to {fname}")
                except Exception as e:
                    QMessageBox.critical(self, "Error", f"Failed to save: {e}")

    # Server functionality
    def toggle_server(self):
        if hasattr(self, 'server_thread') and self.server_thread and self.server_thread.is_alive():
             self.stop_server()
        else:
             self.start_server()

    def start_server(self):
        port_txt = self.port_input.text()
        try:
            port = int(port_txt)
        except ValueError:
            QMessageBox.warning(self, "Invalid Port", "Please enter a valid port number.")
            return
            
        if not self.model_manager.current_model:
             # Allowed to start without model, but requests will fail. 
             # Maybe warn?
             pass

        from backend.server import ServerThread
        self.server_thread = ServerThread(self.model_manager, port=port)
        self.server_thread.start()
        
        self.server_btn.setText("Stop Serving")
        self.server_btn.setObjectName("DestructiveButton") # Red
        # Re-apply style for obj name change
        self.server_btn.style().unpolish(self.server_btn)
        self.server_btn.style().polish(self.server_btn)
        
        self.server_status.setText(f"Serving on http://localhost:{port}")
        self.port_input.setEnabled(False)

    def stop_server(self):
        if hasattr(self, 'server_thread') and self.server_thread:
            self.server_thread.stop()
            # Uvicorn thread stopping is tricky, might not be instant.
            self.server_thread = None
            
        self.server_btn.setText("Start Serving")
        self.server_btn.setObjectName("PrimaryButton")
        self.server_btn.style().unpolish(self.server_btn)
        self.server_btn.style().polish(self.server_btn)
        
        self.server_status.setText("Server Stopped")
        self.port_input.setEnabled(True)

    def closeEvent(self, event):
        self.stop_server()
        event.accept()

if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
