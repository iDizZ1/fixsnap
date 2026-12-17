"""Включение лицензии и шрифта из закреплённого дистрибутива в wheel."""

from importlib.resources import files
from pathlib import Path

from setuptools import setup
from setuptools.command.build_py import build_py


class BuildDocuments(build_py):
    def run(self):
        super().run()
        target = Path(self.build_lib) / "app/modules/documents/fonts"
        target.mkdir(parents=True, exist_ok=True)
        for name in ("Roboto-Regular.ttf", "LICENSE"):
            (target / name).write_bytes(files("font_roboto").joinpath("files", name).read_bytes())


setup(cmdclass={"build_py": BuildDocuments})
