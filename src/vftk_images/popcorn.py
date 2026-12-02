import pathlib
import tomllib

import attrs

from . import drive
from .core import GenerateImage

containers_path = pathlib.Path(__file__).parent.absolute() / "containers"
images_path = pathlib.Path(__file__).parent.absolute() / "images"
repositories_path = pathlib.Path(__file__).parent.absolute() / "repositories.toml"

@attrs.define
class PopcornImage(GenerateImage):
    """Image with the spherical (pvf.svf) and Popcorn (pvf.popcorn,
    pvf.cleanpop) void finders."""

    def pipeline(self):
        """Build the complete Popcorn Apptainer image."""

        repository = tomllib.loads(repositories_path.read_text())["popcorn"]

        self.add_post_env_vars(
            {"DEBIAN_FRONTEND":"noninteractive"}
        )
        self.add_build_tools()

        self.system_libraries(
            libraries={
                "libopenmpi-dev": None,
                "openmpi-bin": None,
            }
        )

        self.git_clone(
            repository_url=repository["url"],
            branch=repository["version"],
            destination="/opt/popcorn",
        )

        # spdlog is a git submodule. MARCH is not given so the executables
        # are built for a generic x86_64 target.
        self.compile_source(
            commands=[
                "cd /opt/popcorn",
                "git submodule update --init --recursive",
                "make -j$(nproc)",
            ]
        )

        self.add_env_vars(
            vars={
                "PATH": "/opt/popcorn:$PATH",
            }
        )

        # No 'cd' here: the configuration file uses paths of the working
        # directory where the executables are invoked.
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
                "test -x /opt/popcorn/pvf.svf",
                "test -x /opt/popcorn/pvf.popcorn",
                "test -x /opt/popcorn/pvf.cleanpop",
                "which mpirun",
            ]
        )


if __name__ == "__main__":
    gen = PopcornImage(
        project_name="popcorn",
        version="0.0.1",
        workdir_def=containers_path,
        workdir_sif=images_path,
    )
    gen.pipeline()
    gen.to_sif()
    gen.upload(drive.drive_service(), overwrite=False)
