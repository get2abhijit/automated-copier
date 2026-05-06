# Automated Build Copier

A configurable Python utility that copies a specific file from the latest build folder in a shared source location to a local destination.

## Features
- Finds the latest build folder from immediate child folders that match a configurable naming regex.
- Uses version-aware comparison for numeric dotted folder names like `20.26.0.186`.
- Builds the target filename from a configurable template, for example `CadCam_{build_folder}_Setup.7z`.
- Supports fallback to timestamp-based selection when folder names are matched by regex but are not numeric versions.
- Logs all activity and errors to a rotating log file.
- Supports manual runs via CLI or batch file.
- Supports a basic GUI (Tkinter) for manual copy and schedule creation.
- Supports Windows Task Scheduler task creation with custom time and frequencies (minute, hourly, daily, weekly, monthly, once).

## Project Files
- `copier.py`: Core logic (config load, latest folder detection, copy, logging).
- `cli.py`: Command-line entrypoint and optional scheduled task creation.
- `gui.py`: Basic GUI for user input, copy run, and task creation.
- `config.json`: Main editable configuration file.
- `config.template.json`: Placeholder template version of config.
- `run_copy.bat`: Batch wrapper for CLI run.
- `dry_run_copy.bat`: Batch wrapper for dry-run validation (no file copy).
- `launch_gui.bat`: Batch wrapper to launch GUI.
- `.gitignore`: Ignore logs, virtual envs, and local helper file.
- `git-commands.local.txt`: Optional untracked notes for git commands.

## Requirements
- Windows
- Python 3.9+

No third-party packages are required.

## Setup
1. Open terminal in this folder.
2. (Optional) create virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

3. Update `config.json` with your real values:
- `source_folder`: shared/network folder that contains build folders.
- `destination_folder`: local folder where the file will be copied.
- `target_file_template`: filename template relative to the selected build folder.
- `build_folder_regex`: regex to match build sub-folder names.
- `target_file`: optional override for a fixed filename; keep `null` for template mode.

Example config for network share:
```json
{
	"source_folder": "\\\\nas\\setups\\application\\release",
	"destination_folder": "c:\\setup\\nightly",
	"target_file": null,
	"target_file_template": "appl_{build_folder}_release.7z",
	"build_folder_regex": "^\\d+\\.\\d+\\.\\d+\\.\\d+$",
	"log_file": "logs/copy_build.log"
}
```

## Manual Run (CLI)
```powershell
python cli.py --config config.json
```

Dry run (no copy, only resolve latest folder/file):
```powershell
python cli.py --config config.json --dry-run
```

With overrides:
```powershell
python cli.py --config config.json --source "\\server\share\builds" --destination "D:\BuildDrops" --target-file-template "appl_{build_folder}_release.7z"
```

Batch file alternative:
```powershell
.\run_copy.bat
```

Dry-run batch:
```powershell
.\dry_run_copy.bat
```

## GUI Run
```powershell
python gui.py
```

Or:
```powershell
.\launch_gui.bat
```

GUI actions:
- Save Config: writes current input values to `config.json`.
- Run Copy Now: runs the copy process immediately.
- Create Scheduled Task: creates a Windows Task Scheduler entry with configurable frequency and start time.
- GUI schedule fields:
	- `Schedule`: minute, hourly, daily, weekly, monthly, once.
	- `Start Time (HH:MM)`: required 24-hour format.
	- `Modifier`: optional interval (`/MO`), for example every 2 hours.
	- `Weekly Days`: used only for weekly schedules (`MON,TUE,...`).
	- `Monthly Day(s)`: used only for monthly schedules (`1` or `1,15,28`).

## Scheduling (CLI)
Create a task named `AutomatedBuildCopier` that runs daily at 09:00:
```powershell
python cli.py --create-task --task-name "AutomatedBuildCopier" --frequency daily --start-time 09:00
```

Weekly schedule:
```powershell
python cli.py --create-task --task-name "AutomatedBuildCopierWeekly" --frequency weekly --start-time 08:30 --days MON,WED,FRI
```

Hourly schedule (every 2 hours):
```powershell
python cli.py --create-task --task-name "AutomatedBuildCopierHourly" --frequency hourly --modifier 2 --start-time 07:00
```

Monthly schedule (days 1 and 15):
```powershell
python cli.py --create-task --task-name "AutomatedBuildCopierMonthly" --frequency monthly --month-days 1,15 --start-time 10:15
```

This uses Windows `schtasks` and runs:
- `cmd /c "<project_path>\run_copy.bat"`

To inspect tasks:
```powershell
schtasks /Query /TN "AutomatedBuildCopier" /V /FO LIST
```

## Logging
- Default log file path: `logs/copy_build.log`.
- Logs include start, configuration summary, selected latest folder, success, and errors.

## Error Handling
The tool handles and logs:
- Missing/inaccessible source folder.
- Missing target file in latest build folder.
- Permission or file-system errors.
- Invalid/missing config JSON.

## Git Notes
Create and use this repository with your configured git identity.

Example:
```powershell
git init
git add .
git commit -m "Initial implementation: automated build copier"
```
