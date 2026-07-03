import re


def safe_filename(name: str) -> str:
    """Convert a display name into a filesystem-safe lowercase filename stem."""
    normalized = name.strip().lower()
    normalized = re.sub(r"[^a-z0-9]+", "_", normalized)
    return normalized.strip("_")
