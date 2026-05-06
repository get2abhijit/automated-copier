"""Core logic for locating and copying the latest build artifact."""

from __future__ import annotations

import json
import logging
import re
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Optional


@dataclass
class CopyConfig:
    source_folder: Path
    destination_folder: Path
    target_file: Optional[str]
    target_file_template: str
    build_folder_regex: str
    log_file: Path

    @classmethod
    def from_dict(cls, data: dict) -> "CopyConfig":
        source = str(data["source_folder"]).strip().replace("/", "\\")
        destination = str(data["destination_folder"]).strip().replace("/", "\\")
        return cls(
            source_folder=Path(source).expanduser(),
            destination_folder=Path(destination).expanduser(),
            target_file=data.get("target_file"),
            target_file_template=data.get(
                "target_file_template", "CadCam_{build_folder}_Setup.7z"
            ),
            build_folder_regex=data.get(
                "build_folder_regex", r"^\d+\.\d+\.\d+\.\d+$"
            ),
            log_file=Path(data.get("log_file", "logs/copy_build.log")).expanduser(),
        )


class BuildCopyError(RuntimeError):
    """Raised when the copy operation cannot complete."""


def load_config(config_path: Path) -> CopyConfig:
    with config_path.open("r", encoding="utf-8") as fp:
        data = json.load(fp)
    return CopyConfig.from_dict(data)


def setup_logger(log_path: Path) -> logging.Logger:
    logger = logging.getLogger("build_copier")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    log_path.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s", "%Y-%m-%d %H:%M:%S"
    )

    file_handler = RotatingFileHandler(
        log_path, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)
    return logger


def _latest_file_mtime(folder: Path) -> Optional[float]:
    latest = None
    for path in folder.rglob("*"):
        if path.is_file():
            mtime = path.stat().st_mtime
            latest = mtime if latest is None else max(latest, mtime)
    return latest


def _parse_version_folder(name: str) -> Optional[tuple[int, ...]]:
    parts = name.split(".")
    if not parts or any(not part.isdigit() for part in parts):
        return None
    return tuple(int(part) for part in parts)


def find_latest_build_folder(source_folder: Path, build_folder_regex: str) -> Path:
    if not source_folder.exists():
        raise BuildCopyError(f"Source folder does not exist: {source_folder}")

    if not source_folder.is_dir():
        raise BuildCopyError(f"Source path is not a folder: {source_folder}")

    name_pattern = re.compile(build_folder_regex)
    latest_folder = None
    latest_version = None
    latest_mtime = None

    for child in source_folder.iterdir():
        if not child.is_dir() or not name_pattern.match(child.name):
            continue

        parsed_version = _parse_version_folder(child.name)
        if parsed_version is not None:
            if latest_version is None or parsed_version > latest_version:
                latest_version = parsed_version
                latest_folder = child
            continue

        child_latest = _latest_file_mtime(child)
        if child_latest is not None and (latest_mtime is None or child_latest > latest_mtime):
            latest_mtime = child_latest
            latest_folder = child

    if latest_folder is None:
        raise BuildCopyError(
            f"No build folders with files were found under: {source_folder}"
        )

    return latest_folder


def resolve_copy_paths(config: CopyConfig) -> tuple[Path, Path, Path]:
    latest_folder = find_latest_build_folder(
        config.source_folder, config.build_folder_regex
    )

    target_relative = (
        config.target_file
        if config.target_file
        else config.target_file_template.format(build_folder=latest_folder.name)
    )
    source_file = latest_folder / target_relative
    if not source_file.exists() or not source_file.is_file():
        raise BuildCopyError(
            f"Target file '{target_relative}' not found in: {latest_folder}"
        )

    destination_file = config.destination_folder / source_file.name
    return latest_folder, source_file, destination_file


def _copy_with_progress(source_file: Path, destination_file: Path) -> None:
    total_size = source_file.stat().st_size
    copied_size = 0
    last_percent = -1
    chunk_size = 64 * 1024 * 1024

    with source_file.open("rb") as src, destination_file.open("wb") as dst:
        if total_size == 0:
            print("Copy progress: 100%")

        while True:
            chunk = src.read(chunk_size)
            if not chunk:
                break

            dst.write(chunk)
            copied_size += len(chunk)

            if total_size > 0:
                percent = min(100, int((copied_size * 100) / total_size))
                if percent != last_percent:
                    sys.stdout.write(f"\rCopy progress: {percent:3d}%")
                    sys.stdout.flush()
                    last_percent = percent

    if total_size > 0 and last_percent < 100:
        sys.stdout.write("\rCopy progress: 100%")
        sys.stdout.flush()

    sys.stdout.write("\n")
    shutil.copystat(source_file, destination_file)


def copy_from_latest_build(config: CopyConfig, dry_run: bool = False) -> Path:
    logger = setup_logger(config.log_file)
    started = datetime.now().isoformat(timespec="seconds")
    logger.info("Copy process started at %s", started)
    if dry_run:
        logger.info("Dry run mode: enabled (no files will be copied)")
    logger.info("Source folder: %s", config.source_folder)
    logger.info("Destination folder: %s", config.destination_folder)
    logger.info("Target file template: %s", config.target_file_template)
    if config.target_file:
        logger.info("Target file override: %s", config.target_file)

    try:
        latest_folder, source_file, destination_file = resolve_copy_paths(config)
        logger.info("Latest build folder found: %s", latest_folder)
        logger.info("Resolved source file: %s", source_file)
        logger.info("Resolved destination file: %s", destination_file)

        if dry_run:
            logger.info("Dry run complete. No file copy performed.")
            return destination_file

        config.destination_folder.mkdir(parents=True, exist_ok=True)
        _copy_with_progress(source_file, destination_file)

        logger.info("File copied successfully to: %s", destination_file)
        print(f"Copy complete: {destination_file}")
        return destination_file
    except PermissionError as exc:
        logger.exception("Permission error while accessing folders or files")
        raise BuildCopyError("Permission denied while reading or writing files") from exc
    except OSError as exc:
        logger.exception("OS error while copying build file")
        raise BuildCopyError(str(exc)) from exc
