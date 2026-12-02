import pathlib
import tomllib

import attrs

from . import drive
from .core import GenerateImage

containers_path = pathlib.Path(__file__).parent.absolute() / "containers"
images_path = pathlib.Path(__file__).parent.absolute() / "images"
repositories_path = pathlib.Path(__file__).parent.absolute() / "repositories.toml"

@attrs.define
class SparklingImage(GenerateImage):



    def pipeline(self):
        """Build the complete Sparkling Apptainer image."""

        repository = tomllib.loads(repositories_path.read_text())["sparkling"]

        self.add_post_env_vars(
            {"DEBIAN_FRONTEND":"noninteractive"}
        )
        self.add_build_tools()

        self.system_libraries(
            libraries={
                "libgsl-dev": None,
                "libopenmpi-dev": None,
                "openmpi-bin": None,
            }
        )

        self.compile_source(
            commands=[
                "wget -q https://github.com/Kitware/CMake/releases/download/v4.2.3/cmake-4.2.3-linux-$(uname -m).sh -O /tmp/cmake.sh",
                "chmod +x /tmp/cmake.sh",
                "/tmp/cmake.sh --skip-license --prefix=/usr/local",
                "rm /tmp/cmake.sh",
                "cmake --version",
            ]
        )

        self.git_clone(
            repository_url=repository["url"],
            branch=repository["version"],
            destination="/opt/Sparkling",
        )

        self.compile_source(
            commands=[
                "cd /opt/Sparkling",
                "rm -rf build",
                "mkdir build",
                "cd build",
                "cmake ..",
                "make -j$(nproc)",
            ]
        )

        self.add_env_vars(
            vars={
                "PATH": "/opt/Sparkling/build:$PATH",
            }
        )

        self.add_runscript(
            runscript=[
                "cd /opt/Sparkling",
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
                "test -x /opt/Sparkling/build/sparkling_box",
                "test -x /opt/Sparkling/build/sparkling_survey",
                "which mpirun",
                "which mpicc"
            ]
        )



if __name__ == "__main__":
    gen = SparklingImage(
        project_name="sparkling",
        version="0.0.1",
        workdir_def=containers_path,
        workdir_sif=images_path,
    )
    gen.pipeline()
    gen.to_sif()
    gen.upload(drive.drive_service(), overwrite=False)


