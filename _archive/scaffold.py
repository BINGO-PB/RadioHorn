from pathlib import Path

PROJECT_NAME = "radioastro"

structure = {
    "src": {
        "domain": {
            "shared": [
                "observer.py",
                "timerange.py",
                "celestial_object.py",
                "frequency_range.py",
                "pointing.py",
                "beam_pattern.py",
            ],
            "observation": [
                "observation.py",
                "metadata.py",
                "repositories.py",
            ],
            "acquisition": [
                "antenna.py",
                "spectrometer.py",
            ],
            "planning": [
                "planner.py",
                "constraints.py",
            ],
        },
        "application": {
            "services": [
                "acquisition_service.py",
                "planning_service.py",
                "observation_service.py",
                "metadata_enrichment_service.py",
            ],
            "eventbus": [
                "events.py",
            ],
        },
        "infrastructure": {
            "repositories": [
                "sql_repository.py",
                "observation_data_repository.py",
            ],
            "storage": [
                "storage_engine.py",
                "hdf5_engine.py",
                "fits_engine.py",
                "zarr_engine.py",
            ],
            "adapters": [
                "usrp_adapter.py",
                "skarab_adapter.py",
                "callisto_adapter.py",
                "astroquery_adapter.py",
                "skyfield_adapter.py",
            ],
            "time": [
                "gps_provider.py",
                "ntp_provider.py",
            ],
            "catalog": [
                "simbad_repository.py",
                "horizons_repository.py",
            ],
        },
        "presentation": {
            "api": [
                "routes.py",
            ],
            "dashboard": [
                "panel_app.py",
            ],
            "cli": [
                "main.py",
            ],
            "notebooks": [],
        },
        "tests": {
            "domain": [],
            "application": [],
            "infrastructure": [],
        },
    },
    "docs": [
        "architecture.md",
        "domain_model.md",
    ],
    ".": [
        "README.md",
        "pyproject.toml",
        ".gitignore",
    ],
}


def create_structure(base: Path, tree: dict):

    for name, content in tree.items():
        current = base / name

        current.mkdir(parents=True, exist_ok=True)

        init_file = current / "__init__.py"

        if not init_file.exists():
            init_file.touch()

        if isinstance(content, dict):
            create_structure(current, content)

        elif isinstance(content, list):
            for item in content:
                path = current / item

                path.touch(exist_ok=True)


def create_root_files(root: Path):

    readme = root / "README.md"

    if not readme.exists():
        readme.write_text(f"# {PROJECT_NAME}\n")

    pyproject = root / "pyproject.toml"

    if not pyproject.exists():
        pyproject.write_text(
            """
[project]
name="radioastro"
version="0.1.0"
requires-python=">=3.12"

dependencies=[
    "pydantic",
    "sqlmodel",
    "astropy",
    "numpy",
    "h5py",
    "skyfield",
    "astroquery",
    "panel",
]
""".strip()
        )

    gitignore = root / ".gitignore"

    if not gitignore.exists():
        gitignore.write_text(
            """
__pycache__/
*.pyc
*.h5
*.fits
*.zarr
.ipynb_checkpoints/
.pytest_cache/
dist/
build/
.venv/
""".strip()
        )


if __name__ == "__main__":
    root = Path(PROJECT_NAME)

    root.mkdir(exist_ok=True)

    create_structure(root, structure)

    create_root_files(root)

    print(f"Project {PROJECT_NAME} created.")
