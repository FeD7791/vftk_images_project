import pathlib
import tomllib

import attrs

from . import drive
from .core import GenerateImage

containers_path = pathlib.Path(__file__).parent.absolute() / "containers"
images_path = pathlib.Path(__file__).parent.absolute() / "images"
repositories_path = pathlib.Path(__file__).parent.absolute() / "repositories.toml"

@attrs.define
class ZobovImage(GenerateImage):

    def pipeline(self):
        """Build the complete ZOBOV Apptainer image."""

        repository = tomllib.loads(repositories_path.read_text())["zobov"]

        self.add_post_env_vars(
            {"DEBIAN_FRONTEND":"noninteractive"}
        )
        self.add_build_tools()

        self.git_clone(
            repository_url=repository["url"],
            branch=repository["version"],
            destination="/opt/zobov",
        )

        # The top level Makefile builds qhull and installs the ZOBOV
        # executables in /opt/zobov/bin
        self.compile_source(
            commands=[
                "cd /opt/zobov",
                "make",
            ]
        )

        self.add_env_vars(
            vars={
                "PATH": "/opt/zobov/bin:$PATH",
            }
        )

        # No 'cd' here: ZOBOV reads and writes its files relative to the
        # working directory where it is invoked.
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
                "test -x /opt/zobov/bin/vozinit",
                "test -x /opt/zobov/bin/voz1b1",
                "test -x /opt/zobov/bin/voztie",
                "test -x /opt/zobov/bin/jozov",
            ]
        )


if __name__ == "__main__":
    gen = ZobovImage(
        project_name="zobov",
        version="0.0.1",
        workdir_def=containers_path,
        workdir_sif=images_path,
    )
    gen.pipeline()
    gen.to_sif()
    gen.upload(drive.drive_service(), overwrite=False)
