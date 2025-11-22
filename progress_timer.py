# progress_timer.py
import customtkinter as ctk
import time
import re
import threading


class ProgressTimer:
    def __init__(self, parent_frame):
        # Таймер + статус
        self.timer_label = ctk.CTkLabel(
            parent_frame,
            text="Готов к работе",
            font=ctk.CTkFont(size=12)
        )
        self.timer_label.pack(side="left", padx=15, pady=8)

        # Прогресс-бар
        self.progress = ctk.CTkProgressBar(
            parent_frame,
            width=300,
            height=12,
            corner_radius=6,
            mode="determinate"
        )
        self.progress.pack(side="right", padx=15, pady=8)
        self.progress.set(0)

        self.start_time = None
        self.running = False
        self.last_update = 0

    def start(self):
        if self.running:
            return
        self.running = True
        self.start_time = time.time()
        self.progress.set(0)
        self.timer_label.configure(text="0:00")
        self._start_timer_thread()

    def stop(self):
        self.running = False
        self.progress.set(1.0)
        elapsed = int(time.time() - self.start_time)
        mins, secs = divmod(elapsed, 60)
        if mins > 0:
            self.timer_label.configure(text=f"Готово за {mins}м {secs}с")
        else:
            self.timer_label.configure(text=f"Готово за {secs}с")

    def _start_timer_thread(self):
        def timer_loop():
            while self.running:
                if not self.start_time:
                    continue
                elapsed = int(time.time() - self.start_time)
                mins, secs = divmod(elapsed, 60)
                self.timer_label.configure(text=f"{mins}:{secs:02d}")

                # Плавная анимация, если нет реального прогресса
                if time.time() - self.last_update > 2.0:
                    current = self.progress.get()
                    self.progress.set(min(current + 0.008, 0.95))  # медленно ползёт до 95%

                time.sleep(0.5)

        threading.Thread(target=timer_loop, daemon=True).start()

    def update_percent(self, text: str):
        """Парсит вывод clip-interrogator / tqdm"""
        if not self.running:
            return

        self.last_update = time.time()

        # 1. Проценты: "45%"
        m = re.search(r'(\d+)%', text)
        if m:
            percent = int(m.group(1)) / 100
            self.progress.set(percent)
            return

        # 2. Шаги: "12/50"
        m = re.search(r'(\d+)/(\d+)', text)
        if m:
            cur, total = int(m.group(1)), int(m.group(2))
            self.progress.set(cur / total)
            return

        # 3. Время: [00:05<00:12, 1.23s/it]
        m = re.search(r'\[(\d+:\d+)<([^,]+)', text)
        if m:
            elapsed = m.group(1)
            self.timer_label.configure(text=f"≈ {elapsed} elapsed")