"""Basic Tkinter GUI for manual copy and scheduled task creation."""

from __future__ import annotations

import json
import re
import subprocess
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from copier import BuildCopyError, CopyConfig, copy_from_latest_build


class CopierGUI:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Automated Build Copier")
        self.root.geometry("700x320")
        self.config_path = Path("config.json")

        self.source_var = tk.StringVar()
        self.destination_var = tk.StringVar()
        self.target_file_template_var = tk.StringVar()
        self.build_folder_regex_var = tk.StringVar(value=r"^\d+\.\d+\.\d+\.\d+$")
        self.frequency_var = tk.StringVar(value="daily")
        self.start_time_var = tk.StringVar(value="09:00")
        self.modifier_var = tk.StringVar(value="")
        self.days_var = tk.StringVar(value="MON")
        self.month_days_var = tk.StringVar(value="1")
        self.task_name_var = tk.StringVar(value="AutomatedBuildCopier")

        self._build_ui()
        self._load_config_if_present()

    def _build_ui(self) -> None:
        frame = ttk.Frame(self.root, padding=12)
        frame.pack(fill=tk.BOTH, expand=True)

        self._add_path_row(frame, "Source Folder", self.source_var, 0, folder=True)
        self._add_path_row(frame, "Destination Folder", self.destination_var, 1, folder=True)
        self._add_path_row(
            frame,
            "Target File Template",
            self.target_file_template_var,
            2,
            folder=False,
        )

        ttk.Label(frame, text="Build Folder Regex").grid(row=3, column=0, sticky="w", pady=6)
        ttk.Entry(frame, textvariable=self.build_folder_regex_var, width=50).grid(
            row=3, column=1, sticky="we", padx=6
        )

        ttk.Label(frame, text="Task Name").grid(row=4, column=0, sticky="w", pady=6)
        ttk.Entry(frame, textvariable=self.task_name_var, width=50).grid(
            row=4, column=1, sticky="we", padx=6
        )

        ttk.Label(frame, text="Schedule").grid(row=5, column=0, sticky="w", pady=6)
        ttk.Combobox(
            frame,
            textvariable=self.frequency_var,
            values=["minute", "hourly", "daily", "weekly", "monthly", "once"],
            state="readonly",
            width=47,
        ).grid(row=5, column=1, sticky="we", padx=6)

        ttk.Label(frame, text="Start Time (HH:MM)").grid(row=6, column=0, sticky="w", pady=6)
        ttk.Entry(frame, textvariable=self.start_time_var, width=50).grid(
            row=6, column=1, sticky="we", padx=6
        )

        ttk.Label(frame, text="Modifier (optional)").grid(row=7, column=0, sticky="w", pady=6)
        ttk.Entry(frame, textvariable=self.modifier_var, width=50).grid(
            row=7, column=1, sticky="we", padx=6
        )

        ttk.Label(frame, text="Weekly Days (MON,TUE,...)").grid(
            row=8, column=0, sticky="w", pady=6
        )
        ttk.Entry(frame, textvariable=self.days_var, width=50).grid(
            row=8, column=1, sticky="we", padx=6
        )

        ttk.Label(frame, text="Monthly Day(s)").grid(row=9, column=0, sticky="w", pady=6)
        ttk.Entry(frame, textvariable=self.month_days_var, width=50).grid(
            row=9, column=1, sticky="we", padx=6
        )

        button_row = ttk.Frame(frame)
        button_row.grid(row=10, column=0, columnspan=3, sticky="we", pady=18)

        ttk.Button(button_row, text="Save Config", command=self.save_config).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(button_row, text="Run Copy Now", command=self.run_copy).pack(
            side=tk.LEFT, padx=4
        )
        ttk.Button(button_row, text="Create Scheduled Task", command=self.create_task).pack(
            side=tk.LEFT, padx=4
        )

        frame.columnconfigure(1, weight=1)

    def _add_path_row(
        self, frame: ttk.Frame, label: str, variable: tk.StringVar, row: int, folder: bool
    ) -> None:
        ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=6)
        ttk.Entry(frame, textvariable=variable, width=50).grid(
            row=row, column=1, sticky="we", padx=6
        )
        if folder:
            ttk.Button(
                frame,
                text="Browse",
                command=lambda var=variable: self._pick_folder(var),
            ).grid(row=row, column=2, sticky="e")

    def _pick_folder(self, variable: tk.StringVar) -> None:
        selected = filedialog.askdirectory()
        if selected:
            variable.set(selected)

    def _load_config_if_present(self) -> None:
        if not self.config_path.exists():
            return

        with self.config_path.open("r", encoding="utf-8") as fp:
            data = json.load(fp)

        self.source_var.set(data.get("source_folder", ""))
        self.destination_var.set(data.get("destination_folder", ""))
        self.target_file_template_var.set(
            data.get("target_file_template", "CadCam_{build_folder}_Setup.7z")
        )
        self.build_folder_regex_var.set(
            data.get("build_folder_regex", r"^\d+\.\d+\.\d+\.\d+$")
        )

    def save_config(self) -> None:
        data = {
            "source_folder": self.source_var.get().strip(),
            "destination_folder": self.destination_var.get().strip(),
            "target_file": None,
            "target_file_template": self.target_file_template_var.get().strip(),
            "build_folder_regex": self.build_folder_regex_var.get().strip(),
            "log_file": "logs/copy_build.log",
        }

        with self.config_path.open("w", encoding="utf-8") as fp:
            json.dump(data, fp, indent=2)

        messagebox.showinfo("Saved", f"Configuration saved to {self.config_path}")

    def _config_from_ui(self) -> CopyConfig:
        return CopyConfig.from_dict(
            {
                "source_folder": self.source_var.get().strip(),
                "destination_folder": self.destination_var.get().strip(),
                "target_file": None,
                "target_file_template": self.target_file_template_var.get().strip(),
                "build_folder_regex": self.build_folder_regex_var.get().strip(),
                "log_file": "logs/copy_build.log",
            }
        )

    def run_copy(self) -> None:
        try:
            config = self._config_from_ui()
            copied = copy_from_latest_build(config)
            messagebox.showinfo("Success", f"Copied file to:\n{copied}")
        except BuildCopyError as exc:
            messagebox.showerror("Copy Failed", str(exc))
        except Exception as exc:
            messagebox.showerror("Unexpected Error", str(exc))

    def create_task(self) -> None:
        task_name = self.task_name_var.get().strip() or "AutomatedBuildCopier"
        frequency = self.frequency_var.get().strip().lower()
        start_time = self.start_time_var.get().strip() or "09:00"
        modifier = self.modifier_var.get().strip()
        days = self.days_var.get().strip()
        month_days = self.month_days_var.get().strip()
        script_path = Path(__file__).parent / "run_copy.bat"

        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", start_time):
            messagebox.showerror("Invalid Time", "Start time must be in HH:MM (24-hour) format.")
            return

        schedule_map = {
            "minute": "MINUTE",
            "hourly": "HOURLY",
            "daily": "DAILY",
            "weekly": "WEEKLY",
            "monthly": "MONTHLY",
            "once": "ONCE",
        }
        schedule_token = schedule_map.get(frequency)
        if not schedule_token:
            messagebox.showerror(
                "Invalid Schedule",
                "Frequency must be one of minute, hourly, daily, weekly, monthly, once.",
            )
            return

        command = [
            "schtasks",
            "/Create",
            "/F",
            "/TN",
            task_name,
            "/SC",
            schedule_token,
            "/ST",
            start_time,
            "/TR",
            f'cmd /c "{script_path}"',
        ]

        if modifier and frequency in {"minute", "hourly", "daily", "weekly", "monthly"}:
            command.extend(["/MO", modifier])

        if frequency == "weekly" and days:
            command.extend(["/D", days])

        if frequency == "monthly" and month_days:
            command.extend(["/D", month_days])

        completed = subprocess.run(command, check=False, capture_output=True, text=True)
        if completed.returncode != 0:
            messagebox.showerror(
                "Schedule Failed",
                completed.stderr.strip() or "Failed to create scheduled task",
            )
            return

        messagebox.showinfo(
            "Scheduled", f"Task '{task_name}' created ({frequency}) at {start_time}."
        )


def main() -> None:
    root = tk.Tk()
    app = CopierGUI(root)
    _ = app
    root.mainloop()


if __name__ == "__main__":
    main()
