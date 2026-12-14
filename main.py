from __future__ import annotations

import queue
import shutil
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


SUPPORTED_EXTENSIONS = {
    ".3gp", ".arw", ".avi", ".bmp", ".cr2", ".dng", ".gif", ".heic",
    ".heif", ".jpeg", ".jpg", ".m2ts", ".m4v", ".mkv", ".mov", ".mp4",
    ".mpeg", ".mpg", ".mts", ".nef", ".png", ".tif", ".tiff", ".webp",
    ".wmv",
}


def clean_file(source: Path, output_dir: Path, exiftool: str) -> Path:
    """Write a metadata-stripped copy without modifying the source file."""
    destination = output_dir / f"{source.stem}_clean{source.suffix}"
    suffix = 2
    # Keep existing results intact when a file with the same name is processed again.
    while destination.exists():
        destination = output_dir / f"{source.stem}_clean_{suffix}{source.suffix}"
        suffix += 1

    result = subprocess.run(
        [exiftool, "-all=", "-o", str(destination), str(source)],
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(detail or f"ExifTool zakończył pracę kodem {result.returncode}.")
    if not destination.is_file() or destination.stat().st_size == 0:
        raise RuntimeError("ExifTool nie utworzył poprawnego pliku wynikowego.")
    return destination


class PhotoInfoCleaner:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("PhotoInfoCleaner")
        self.root.geometry("780x590")
        self.root.minsize(650, 480)

        self.files: list[Path] = []
        self.output_dir: Path | None = None
        self.events: queue.Queue[tuple[str, object]] = queue.Queue()
        self.processing = False

        self._build_ui()
        self.root.after(100, self._poll_events)

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=22)
        frame.pack(fill="both", expand=True)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(2, weight=1)

        ttk.Label(frame, text="PhotoInfoCleaner", font=("TkDefaultFont", 20, "bold")).grid(
            row=0, column=0, sticky="w"
        )
        ttk.Label(
            frame,
            text="Usuń metadane EXIF i inne informacje z obrazów oraz filmów.",
        ).grid(row=1, column=0, sticky="w", pady=(4, 16))

        files_panel = ttk.LabelFrame(frame, text="Pliki do oczyszczenia", padding=10)
        files_panel.grid(row=2, column=0, sticky="nsew")
        files_panel.columnconfigure(0, weight=1)
        files_panel.rowconfigure(0, weight=1)

        self.file_list = tk.Listbox(
            files_panel, selectmode=tk.EXTENDED, activestyle="dotbox", height=12
        )
        self.file_list.grid(row=0, column=0, sticky="nsew")
        scrollbar = ttk.Scrollbar(files_panel, orient="vertical", command=self.file_list.yview)
        scrollbar.grid(row=0, column=1, sticky="ns")
        self.file_list.configure(yscrollcommand=scrollbar.set)

        actions = ttk.Frame(files_panel)
        actions.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.add_button = ttk.Button(actions, text="Dodaj pliki…", command=self._add_files)
        self.add_button.pack(side="left")
        self.remove_button = ttk.Button(
            actions, text="Usuń zaznaczone", command=self._remove_selected
        )
        self.remove_button.pack(side="left", padx=(8, 0))
        self.clear_button = ttk.Button(actions, text="Wyczyść listę", command=self._clear_files)
        self.clear_button.pack(side="left", padx=(8, 0))
        self.count_label = ttk.Label(actions, text="0 plików")
        self.count_label.pack(side="right")

        output_frame = ttk.LabelFrame(frame, text="Folder wynikowy", padding=10)
        output_frame.grid(row=3, column=0, sticky="ew", pady=(14, 0))
        output_frame.columnconfigure(0, weight=1)
        self.output_label = ttk.Label(output_frame, text="Nie wybrano folderu")
        self.output_label.grid(row=0, column=0, sticky="w")
        self.output_button = ttk.Button(
            output_frame, text="Wybierz folder…", command=self._choose_output
        )
        self.output_button.grid(row=0, column=1, padx=(10, 0))

        footer = ttk.Frame(frame)
        footer.grid(row=4, column=0, sticky="ew", pady=(14, 0))
        footer.columnconfigure(0, weight=1)
        self.status_label = ttk.Label(
            footer,
            text="Oryginały nie zostaną zmienione. Wyniki otrzymają końcówkę _clean.",
            wraplength=500,
        )
        self.status_label.grid(row=0, column=0, sticky="w")
        self.progress = ttk.Progressbar(footer, mode="determinate", length=160)
        self.progress.grid(row=0, column=1, padx=(12, 12))
        self.process_button = ttk.Button(
            footer, text="Oczyść pliki", command=self._start_processing
        )
        self.process_button.grid(row=0, column=2)

    def _add_files(self) -> None:
        selected = filedialog.askopenfilenames(
            title="Wybierz obrazy lub filmy",
            filetypes=[
                ("Obrazy i filmy", "*.jpg *.jpeg *.png *.tif *.tiff *.webp *.heic *.heif *.gif *.bmp *.dng *.cr2 *.nef *.arw *.mp4 *.mov *.m4v *.avi *.mkv *.3gp *.mts *.m2ts *.wmv *.mpg *.mpeg"),
                ("Wszystkie pliki", "*"),
            ],
        )
        existing = set(self.files)
        for name in selected:
            path = Path(name)
            if path.suffix.lower() in SUPPORTED_EXTENSIONS and path not in existing:
                self.files.append(path)
                existing.add(path)
        self._refresh_list()

    def _refresh_list(self) -> None:
        self.file_list.delete(0, tk.END)
        for path in self.files:
            self.file_list.insert(tk.END, str(path))
        self.count_label.configure(text=f"{len(self.files)} plików")

    def _remove_selected(self) -> None:
        for index in reversed(self.file_list.curselection()):
            del self.files[index]
        self._refresh_list()

    def _clear_files(self) -> None:
        self.files.clear()
        self._refresh_list()

    def _choose_output(self) -> None:
        selected = filedialog.askdirectory(title="Wybierz folder na oczyszczone pliki")
        if selected:
            self.output_dir = Path(selected)
            self.output_label.configure(text=str(self.output_dir))

    def _set_controls_enabled(self, enabled: bool) -> None:
        state = "normal" if enabled else "disabled"
        for button in (
            self.add_button,
            self.remove_button,
            self.clear_button,
            self.output_button,
            self.process_button,
        ):
            button.configure(state=state)

    def _start_processing(self) -> None:
        if not self.files:
            messagebox.showwarning("Brak plików", "Najpierw dodaj obrazy lub filmy.")
            return
        output_dir = self.output_dir
        if output_dir is None:
            messagebox.showwarning("Brak folderu", "Wybierz folder na oczyszczone pliki.")
            return
        exiftool = shutil.which("exiftool")
        if exiftool is None:
            messagebox.showerror(
                "Brak ExifTool",
                "Nie znaleziono ExifTool. Zainstaluj go poleceniem „brew install exiftool” "
                "i uruchom aplikację ponownie.",
            )
            return

        self.processing = True
        self.progress.configure(maximum=len(self.files), value=0)
        self.status_label.configure(text="Oczyszczanie plików…")
        self._set_controls_enabled(False)
        # Process media off the Tk event loop so large files do not freeze the window.
        threading.Thread(
            target=self._process_files,
            args=(tuple(self.files), output_dir, exiftool),
            daemon=True,
        ).start()

    def _process_files(self, files: tuple[Path, ...], output_dir: Path, exiftool: str) -> None:
        results: list[tuple[Path, str | None]] = []
        for source in files:
            try:
                destination = clean_file(source, output_dir, exiftool)
                results.append((destination, None))
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                results.append((source, str(error)))
            # Tk widgets must only be updated by the main thread.
            self.events.put(("progress", len(results)))
        self.events.put(("finished", results))

    def _poll_events(self) -> None:
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == "progress":
                    self.progress.configure(value=value)
                else:
                    self._finish_processing(value)
        except queue.Empty:
            pass
        self.root.after(100, self._poll_events)

    def _finish_processing(self, value: object) -> None:
        results = value
        assert isinstance(results, list)
        succeeded = [path for path, error in results if error is None]
        failed = [(path, error) for path, error in results if error is not None]
        self.processing = False
        self._set_controls_enabled(True)
        self.status_label.configure(
            text=f"Zakończono: {len(succeeded)} oczyszczonych, {len(failed)} błędów."
        )
        if failed:
            details = "\n".join(f"{path.name}: {error}" for path, error in failed[:8])
            if len(failed) > 8:
                details += f"\n… oraz {len(failed) - 8} kolejnych."
            messagebox.showwarning(
                "Oczyszczanie zakończone z błędami",
                f"Poprawnie oczyszczono: {len(succeeded)}\n\n{details}",
            )
        else:
            messagebox.showinfo(
                "Gotowe",
                f"Oczyszczono {len(succeeded)} plików.\nZapisano w:\n{self.output_dir}",
            )


def main() -> None:
    root = tk.Tk()
    PhotoInfoCleaner(root)
    root.mainloop()


if __name__ == "__main__":
    main()
