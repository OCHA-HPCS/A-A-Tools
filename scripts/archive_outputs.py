"""Archive previous pipeline outputs, keeping only the latest run.

Called automatically by the analysis pipelines after generating new files.
Moves superseded Excel/GIS outputs to an ``archive/`` subfolder inside
the needs-assessment directory.

Protected files (source CSVs, PDFs, PNGs, JSON configs, reference docs)
are never touched.
"""

from pathlib import Path
import shutil


# Extensions that are pipeline *outputs* and should rotate
_OUTPUT_EXTENSIONS = {".xlsx"}

# Files / patterns that must never be archived
_PROTECTED_GLOBS = (
    "*.csv",         # source KoBo CSVs
    "*.json",        # config / tracking JSON
    "*.pdf",         # questionnaire reference
    "*.png",         # logos
    "*.docx",        # reference docs
    "*.jpg", "*.jpeg",
)


def archive_previous(output_dir: Path, keep_files: list[Path]) -> list[Path]:
    """Move old .xlsx outputs to ``output_dir/archive/``, except *keep_files*.

    Parameters
    ----------
    output_dir : Path
        The needs-assessment directory (e.g. ``data/events/sinlaku-fsm/needs-assessment``).
    keep_files : list[Path]
        Absolute paths of files just created by the current pipeline run.
        These will NOT be archived.

    Returns
    -------
    list[Path]
        Paths of files that were moved.
    """
    keep_names = {p.name for p in keep_files}
    archive_dir = output_dir / "archive"

    moved = []
    for f in sorted(output_dir.iterdir()):
        if f.is_dir():
            continue
        if f.suffix.lower() not in _OUTPUT_EXTENSIONS:
            continue
        if f.name in keep_names:
            continue
        # Move to archive
        archive_dir.mkdir(exist_ok=True)
        dest = archive_dir / f.name
        shutil.move(str(f), str(dest))
        moved.append(dest)

    return moved
