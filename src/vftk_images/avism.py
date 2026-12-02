import pathlib
import tomllib

import attrs

from . import drive
from .core import GenerateImage

containers_path = pathlib.Path(__file__).parent.absolute() / "containers"
images_path = pathlib.Path(__file__).parent.absolute() / "images"
repositories_path = pathlib.Path(__file__).parent.absolute() / "repositories.toml"

@attrs.define
class AvismImage(GenerateImage):

    def pipeline(self):
        """Build the complete AVISM Apptainer image."""

        repository = tomllib.loads(repositories_path.read_text())["avism"]

        self.add_post_env_vars(
            {"DEBIAN_FRONTEND":"noninteractive"}
        )
        self.add_build_tools()

        self.system_libraries(
            libraries={
                "gfortran": None,
            }
        )

        self.git_clone(
            repository_url=repository["url"],
            branch=repository["version"],
            destination="/opt/avism",
        )

        # AVISM fixes periodicity at compile time (PERIODIC=0/1), so both
        # binaries are built. FFLAGS is given in the command line to drop the
        # Makefile '-march=native' (the image must run on any x86_64 CPU)
        # without modifying the original sources.
        fflags = '"-O3 -fopenmp -ffast-math -flto=auto -J bin"'
        self.compile_source(
            commands=[
                "cd /opt/avism",
                "mkdir -p build",
                f"make PERIODIC=0 FFLAGS={fflags}",
                "mv avism.x build/avism_nonperiodic.x",
                "make clean",
                f"make PERIODIC=1 FFLAGS={fflags}",
                "mv avism.x build/avism_periodic.x",
            ]
        )

        self.add_env_vars(
            vars={
                "PATH": "/opt/avism/build:$PATH",
            }
        )

        # No 'cd' here: AVISM reads config/, input_data/ and writes
        # output_files/ relative to the working directory where it is invoked.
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
                "test -x /opt/avism/build/avism_nonperiodic.x",
                "test -x /opt/avism/build/avism_periodic.x",
            ]
        )


if __name__ == "__main__":
    gen = AvismImage(
        project_name="avism",
        version="0.0.1",
        workdir_def=containers_path,
        workdir_sif=images_path,
    )
    gen.pipeline()
    gen.to_sif()
    gen.upload(drive.drive_service(), overwrite=False)
