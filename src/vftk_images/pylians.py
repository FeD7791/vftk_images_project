import pathlib
import tomllib

import attrs

from . import drive
from .core import GenerateImage

containers_path = pathlib.Path(__file__).parent.absolute() / "containers"
images_path = pathlib.Path(__file__).parent.absolute() / "images"
repositories_path = pathlib.Path(__file__).parent.absolute() / "repositories.toml"

@attrs.define
class PyliansImage(GenerateImage):

    def pipeline(self):
        """Build the complete Pylians3 Apptainer image."""

        repository = tomllib.loads(repositories_path.read_text())["pylians"]

        self.add_post_env_vars(
            {"DEBIAN_FRONTEND":"noninteractive"}
        )
        self.add_build_tools()

        self.add_native_python() # 3.10 for ubuntu 22.04

        self.git_clone(
            repository_url=repository["url"],
            branch=repository["version"],
            destination="/opt/pylians",
        )

        # setup.py hardcodes '-march=native'; it is replaced only in the copy
        # cloned inside the image so it runs on any x86_64 CPU. The fork
        # sources are not modified.
        self.compile_source(
            commands=[
                "cd /opt/pylians",
                "sed -i 's/-march=native/-march=x86-64/' setup.py",
                "/opt/python/bin/pip install --upgrade pip",
                "/opt/python/bin/pip install .",
            ]
        )

        self.add_env_vars(
            vars={
                "PATH": "/opt/python/bin:$PATH",
            }
        )

        # No 'cd' here: the toolkit runs its script in the working directory.
        self.add_runscript(
            runscript=[
                'exec "$@"',
            ]
        )

        self.add_labels(
            labels=[
                f"Repository {repository['url']}",
                f"RepositoryVersion {repository['version']}",
            ]
        )

        self.add_tests(
            commands=[
                "/opt/python/bin/python -c 'import MAS_library, void_library'",
            ]
        )


if __name__ == "__main__":
    gen = PyliansImage(
        project_name="pylians",
        version="0.0.1",
        workdir_def=containers_path,
        workdir_sif=images_path,
    )
    gen.pipeline()
    gen.to_sif()
    gen.upload(drive.drive_service(), overwrite=False)
