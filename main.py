import os
import threading
import warnings
import customtkinter as ctk
from tkinterdnd2 import TkinterDnD, DND_FILES
from PIL import Image
from clip_interrogator import Config, Interrogator
import pyperclip
import json
from datetime import datetime
import torch
print(torch.cuda.is_available())
print(torch.version.cuda)
print(torch.cuda.device_count())

# Чистая консоль — убираем все предупреждения
#warnings.filterwarnings("ignore")
#os.environ["PYTHONWARNINGS"] = "ignore"
#os.environ["TOKENIZERS_PARALLELISM"] = "false"
if hasattr(torch, 'set_float32_matmul_precision'):
    torch.set_float32_matmul_precision('medium')

from progress_timer import ProgressTimer

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

HISTORY_FILE = "history.json"


class PromptMaster(TkinterDnD.Tk):
    def __init__(self):
        super().__init__()
        self.title("PromptMaster — Drag & Drop → SD Prompt")
        self.geometry("1000x620")
        self.minsize(900, 600)

        self.interrogator = None
        self.history = self.load_history()
        self.current_file = None

        self.setup_ui()
        self.load_model_async()

    def setup_ui(self):
        main = ctk.CTkFrame(self, corner_radius=0, fg_color="#151515")
        main.pack(fill="both", expand=True)

        # Левая панель — превью
        left = ctk.CTkFrame(main, width=360, fg_color="#151515")
        left.pack(side="left", fill="y")
        left.pack_propagate(False)

        self.drop_zone = ctk.CTkLabel(
            left,
            text="Перетащи фото\nили кликни",
            width=340, height=340,
            fg_color="#222222",
            corner_radius=12,
            font=ctk.CTkFont(size=15, weight="bold"),
            anchor="center"
        )
        self.drop_zone.pack(padx=10, pady=10)
        self.drop_zone.drop_target_register(DND_FILES)
        self.drop_zone.dnd_bind('<<Drop>>', self.on_drop)
        self.drop_zone.bind("<Button-1>", lambda e: self.browse())

        ctk.CTkButton(left, text="Выбрать файл", command=self.browse, height=36).pack(pady=(0, 15))

        # Правая панель
        right = ctk.CTkFrame(main, fg_color="#151515")
        right.pack(side="right", fill="both", expand=True)

        self.textbox = ctk.CTkTextbox(right, height=220, font=ctk.CTkFont("Consolas", 13), corner_radius=8)
        self.textbox.pack(fill="x", padx=10, pady=(10, 6))

        actions = ctk.CTkFrame(right, fg_color="transparent")
        actions.pack(fill="x", padx=10, pady=(0, 6))
        ctk.CTkButton(actions, text="Скопировать", command=self.copy_prompt, width=120, height=34).pack(side="left", padx=(0, 6))
        ctk.CTkButton(actions, text="Очистить", command=lambda: self.textbox.delete("0.0", "end"), width=100, height=34).pack(side="left")

        # История: ComboBox + миниатюра рядом
        history_panel = ctk.CTkFrame(right, fg_color="transparent")
        history_panel.pack(fill="x", padx=10, pady=(0, 10))

        self.history_combo = ctk.CTkComboBox(
            history_panel,
            values=["История пуста"],
            command=self.copy_from_history,
            width=400
        )
        self.history_combo.pack(side="left", padx=(0, 10))

        self.history_thumb = ctk.CTkLabel(history_panel, text="", width=60, height=60,
                                          fg_color="#333333", corner_radius=8)
        self.history_thumb.pack(side="left")

        # Статус-бар
        status_bar = ctk.CTkFrame(self, height=40, fg_color="#151515")
        status_bar.pack(side="bottom", fill="x")
        status_bar.pack_propagate(False)

        self.status_label = ctk.CTkLabel(status_bar, text="Загрузка модели...", font=ctk.CTkFont(size=12))
        self.status_label.pack(side="left", padx=15, pady=8)

        self.progress_timer = ProgressTimer(status_bar)
        self.update_history()

    def load_model_async(self):
        def run():
            config = Config()
            config.device = "cuda" if torch.cuda.is_available() else "cpu"
            config.quiet = True
            self.interrogator = Interrogator(config)
            self.after(0, lambda: self.status_label.configure(text="Готово — кидай картинку!"))
        threading.Thread(target=run, daemon=True).start()

    def on_drop(self, event):
        path = event.data.strip('{}')
        if os.path.isfile(path):
            self.process_image(path)

    def browse(self):
        path = ctk.filedialog.askopenfilename(filetypes=[("Изображения", "*.png *.jpg *.jpeg *.webp *.bmp")])
        if path:
            self.process_image(path)

    def process_image(self, path):
        self.status_label.configure(text="Обработка...")
        self.drop_zone.configure(image="", text="Анализирую...")
        self.progress_timer.start()
        self.current_file = path

        def run():
            try:
                img = Image.open(path).convert("RGB")
                prompt = self.interrogator.interrogate(img)
                self.after(0, self.show_result, img, prompt)
            except Exception as e:
                self.after(0, lambda: self.status_label.configure(text=f"Ошибка: {e}"))
                self.after(0, self.progress_timer.stop)

        threading.Thread(target=run, daemon=True).start()

    def show_result(self, img, prompt):
        ctki = ctk.CTkImage(light_image=img, dark_image=img, size=(340, 340))
        self.drop_zone.configure(image=ctki, text="")
        self.drop_zone.image = ctki

        self.textbox.delete("0.0", "end")
        self.textbox.insert("0.0", prompt.strip())

        self.add_to_history(prompt, self.current_file)
        self.update_history()

        self.progress_timer.stop()
        self.status_label.configure(text="Готово!")

    def copy_prompt(self):
        text = self.textbox.get("0.0", "end").strip()
        if text:
            pyperclip.copy(text)
            self.status_label.configure(text="Промпт скопирован!")

    def add_to_history(self, prompt, file_path):
        entry = {
            "time": datetime.now().strftime("%H:%M %d.%m"),
            "file": os.path.basename(file_path),
            "path": file_path,
            "prompt": prompt
        }
        self.history.insert(0, entry)
        self.history = self.history[:30]
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(self.history, f, ensure_ascii=False, indent=2)

    def update_history(self):
        if not self.history:
            self.history_combo.configure(values=["История пуста"])
            self.history_combo.set("История пуста")
            self.history_thumb.configure(image="", text="")
            return

        values = [f"{item['file']} • {item['time']}" for item in self.history]
        self.history_combo.configure(values=values)
        self.history_combo.set(values[0])
        self.show_history_thumb(values[0])

    def copy_from_history(self, selected):
        for item in self.history:
            if selected.startswith(item["file"]):
                pyperclip.copy(item["prompt"].strip())
                self.status_label.configure(text="Скопировано из истории!")
                self.show_history_thumb(selected)
                break

    def show_history_thumb(self, selected):
        for item in self.history:
            if selected.startswith(item["file"]):
                try:
                    img = Image.open(item["path"]).resize((60, 60), Image.Resampling.LANCZOS)
                    thumb = ctk.CTkImage(light_image=img, dark_image=img, size=(60, 60))
                    self.history_thumb.configure(image=thumb, text="")
                    self.history_thumb.image = thumb
                except:
                    self.history_thumb.configure(image="", text="Нет превью")
                break

    def load_history(self):
        if os.path.exists(HISTORY_FILE):
            try:
                with open(HISTORY_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except:
                return []
        return []


if __name__ == "__main__":
    app = PromptMaster()
    app.mainloop()
