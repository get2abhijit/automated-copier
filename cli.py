"""Command-line entrypoint for the build copier."""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path

from copier import BuildCopyError, CopyConfig, copy_from_latest_build


def create_scheduled_task(
    task_name: str,
    frequency: str,
    script_path: Path,
    start_time: str,
    modifier: str | None = None,
    days: str | None = None,
    month_days: str | None = None,
) -> None:
    freq_map = {
        "minute": "MINUTE",
        "hourly": "HOURLY",
        "daily": "DAILY",
        "weekly": "WEEKLY",
        "monthly": "MONTHLY",
        "once": "ONCE",
    }

    if frequency not in freq_map:
        raise ValueError(
            "frequency must be one of: minute, hourly, daily, weekly, monthly, once"
        )

    command = [
        "schtasks",
        "/Create",
        "/F",
        "/TN",
        task_name,
        "/SC",
        freq_map[frequency],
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
        raise BuildCopyError(completed.stderr.strip() or "Failed to create scheduled task")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Copy a target file from the latest build folder."
    )
    parser.add_argument(
        "--config",
        default="config.json",
        help="Path to config file (default: config.json)",
    )
    parser.add_argument("--source", help="Override source folder from config")
    parser.add_argument("--destination", help="Override destination folder from config")
    parser.add_argument("--target-file", help="Override target file from config")
    parser.add_argument(
        "--target-file-template",
        help="Override target file template (for example CadCam_{build_folder}_Setup.7z)",
    )
    parser.add_argument(
        "--build-folder-regex",
        help="Override regex used to match build sub-folders",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Resolve latest folder and target file without copying",
    )
    parser.add_argument(
        "--create-task",
        action="store_true",
        help="Create a Windows scheduled task for this copier",
    )
    parser.add_argument(
        "--task-name",
        default="AutomatedBuildCopier",
        help="Task name used with --create-task",
    )
    parser.add_argument(
        "--frequency",
        choices=["minute", "hourly", "daily", "weekly", "monthly", "once"],
        default="daily",
        help="Schedule frequency used with --create-task",
    )
    parser.add_argument(
        "--start-time",
        default="09:00",
        help="Task start time in HH:MM (24-hour), default 09:00",
    )
    parser.add_argument(
        "--modifier",
        help="Interval modifier for minute/hourly/daily/weekly/monthly frequencies",
    )
    parser.add_argument(
        "--days",
        help="Days for weekly schedule, e.g. MON or MON,WED,FRI",
    )
    parser.add_argument(
        "--month-days",
        help="Days of month for monthly schedule, e.g. 1 or 1,15,28",
    )
    return parser.parse_args()


def merge_overrides(config_path: Path, args: argparse.Namespace) -> CopyConfig:
    with config_path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)

    if args.source:
        data["source_folder"] = args.source
    if args.destination:
        data["destination_folder"] = args.destination
    if args.target_file:
        data["target_file"] = args.target_file
    if args.target_file_template:
        data["target_file_template"] = args.target_file_template
    if args.build_folder_regex:
        data["build_folder_regex"] = args.build_folder_regex

    return CopyConfig.from_dict(data)


def main() -> int:
    args = parse_args()
    config_path = Path(args.config)

    try:
        config = merge_overrides(config_path, args)
        destination_file = copy_from_latest_build(config, dry_run=args.dry_run)
        if args.dry_run:
            print(f"Dry run success: file would be copied to {destination_file}")
        else:
            print(f"Success: copied to {destination_file}")

        if args.create_task:
            batch_path = Path(__file__).parent / "run_copy.bat"
            create_scheduled_task(
                args.task_name,
                args.frequency,
                batch_path,
                args.start_time,
                args.modifier,
                args.days,
                args.month_days,
            )
            print(
                f"Scheduled task '{args.task_name}' created with frequency '{args.frequency}' at {args.start_time}."
            )

        return 0
    except FileNotFoundError:
        print(f"Config file not found: {config_path}")
    except json.JSONDecodeError as exc:
        print(f"Invalid JSON in config file: {exc}")
    except BuildCopyError as exc:
        print(f"Error: {exc}")
    except Exception as exc:  # defensive fallback for CLI robustness
        print(f"Unexpected error: {exc}")

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
