from pathlib import Path

import _archive._arquive.radiotelescope as radiotelescope


###############################################################################
# ----------------------------- GENERAL-----------------------------------------
class Dict2Class:
    def __init__(self, dic, path=None):
        for key in dic:
            setattr(self, key, dic[key])
        self.path = path


class Folder:
    def __init__(self, path: str | Path | None = None):
        self.src_path = Path(radiotelescope.__path__[0]).resolve()
        self.repo_path = self.src_path.parent
        self.tree = self._get_tree(self.src_path.parent)
        self.home = Path.home().resolve()
        self._data = self.repo_path / "data"
        self.data = self._get_tree(self._data)
        self._notebooks = self.repo_path / "notebooks"
        self.notebooks = self._get_tree(self._notebooks)
        self.radiotelescope = self.src_path / "radiotelescope"
        self._settings = self.repo_path / "data/settings"
        self.settings = self._get_tree(self._settings)
        self.path = self.find_file(path)

    def __str__(self) -> str:
        return str(self.path)

    def _get_tree(self, path):
        path = Path(path)
        folders = {}
        for folder in path.iterdir():
            if folder.is_dir():
                folders[folder.name] = folder
        result = Dict2Class(folders, path=path)
        return result

    def find_file(self, path: Path | str) -> Path | None:
        path = path.rstrip("/") if isinstance(path, str) else str(path)
        for item in self.repo_path.rglob(path):
            return item if item.is_file() else None
        return None
