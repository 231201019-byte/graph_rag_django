"""
CLI utility for EmbeddingGemma model archive management.

Examples:
    python -m tools.embedding_model_zip pack \
      --model google/embeddinggemma-300m \
      --output ./artifacts/embeddinggemma-300m.zip

    python -m tools.embedding_model_zip unpack \
      --zip-path ./artifacts/embeddinggemma-300m.zip
"""

import argparse
from pathlib import Path

from aitools.embedder import (
    DEFAULT_MODEL,
    pack_embedding_model_to_zip,
    unpack_embedding_model_zip,
)


def _build_parser() -> argparse.ArgumentParser:
    """Build command-line parser for model zip operations."""
    parser = argparse.ArgumentParser(
        description="Pack and unpack EmbeddingGemma model weights to/from zip",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    pack_parser = subparsers.add_parser(
        "pack",
        help="Download/load model and save as zip archive",
    )
    pack_parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help="Model name or local path (default: google/embeddinggemma-300m)",
    )
    pack_parser.add_argument(
        "--output",
        required=True,
        help="Path to output zip archive",
    )
    pack_parser.add_argument(
        "--device",
        default="",
        help="Optional torch device for model load (cpu or cuda)",
    )
    pack_parser.add_argument(
        "--overwrite",
        action="store_true",
        help="Overwrite existing archive if it already exists",
    )

    unpack_parser = subparsers.add_parser(
        "unpack",
        help="Extract model archive to local folder",
    )
    unpack_parser.add_argument(
        "--zip-path",
        required=True,
        help="Path to model zip archive",
    )
    unpack_parser.add_argument(
        "--extract-dir",
        default="",
        help="Optional extraction directory",
    )
    unpack_parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-extraction even when cache exists",
    )

    return parser


def _print_runtime_hint(zip_path: Path, extract_dir: str) -> None:
    """Print environment variable hints for runtime model loading."""
    print("\nAdd these variables to .env if needed:")
    print(f"EMBEDDING_MODEL_ZIP_PATH={zip_path}")
    if extract_dir:
        print(
            "EMBEDDING_MODEL_EXTRACT_DIR="
            f"{Path(extract_dir).expanduser().resolve()}"
        )


def main() -> None:
    """Entry point for zip utility commands."""
    parser = _build_parser()
    args = parser.parse_args()

    if args.command == "pack":
        archive_path = pack_embedding_model_to_zip(
            model_name=args.model,
            output_zip=args.output,
            device=args.device,
            overwrite=args.overwrite,
        )
        print(f"Archive created: {archive_path}")
        _print_runtime_hint(archive_path, "")
        return

    model_dir = unpack_embedding_model_zip(
        zip_path=args.zip_path,
        extract_dir=args.extract_dir,
        force=args.force,
    )
    print(f"Model extracted to: {model_dir}")
    _print_runtime_hint(
        Path(args.zip_path).expanduser().resolve(),
        args.extract_dir,
    )


if __name__ == "__main__":
    main()
