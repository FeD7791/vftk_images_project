import pathlib
import tomllib

import attrs

from . import drive
from .core import GenerateImage

containers_path = pathlib.Path(__file__).parent.absolute() / "containers"
images_path = pathlib.Path(__file__).parent.absolute() / "images"
repositories_path = pathlib.Path(__file__).parent.absolute() / "repositories.toml"

@attrs.define
class EpaillasVFImage(GenerateImage):

    def pipeline(self):
        """Build the complete Epaillas void finder Apptainer image."""

        repository = tomllib.loads(repositories_path.read_text())["epaillasvf"]

        self.add_post_env_vars(
            {"DEBIAN_FRONTEND":"noninteractive"}
        )
        self.add_build_tools()

        self.system_libraries(
            libraries={
                "gfortran": None,
            }
        )

        self.add_native_python() # 3.10 for ubuntu 22.04

        self.add_python_lib(
            {
                "numpy": "1.26.4",
                "scipy": "1.13.1",
                "PyYAML": "6.0.2",
            }
        )

        self.git_clone(
            repository_url=repository["url"],
            branch=repository["version"],
            destination="/opt/voidfinder",
        )

        # The package looks for its Fortran executables in
        # voidfinder/box/bin, so they are compiled in place and the cloned
        # repository is used through PYTHONPATH.
        self.compile_source(
            commands=[
                "cd /opt/voidfinder",
                "make -C voidfinder/box",
            ]
        )

        self.add_env_vars(
            vars={
                "PATH": "/opt/python/bin:$PATH",
                "PYTHONPATH": "/opt/voidfinder:$PYTHONPATH",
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
                "test -x /opt/voidfinder/voidfinder/box/bin/grow_spheres.exe",
                "test -x /opt/voidfinder/voidfinder/box/bin/recentring.exe",
                "test -x /opt/voidfinder/voidfinder/box/bin/overlapping.exe",
                "/opt/python/bin/python -c 'from voidfinder.box import SphericalVoidFinder'",
            ]
        )


if __name__ == "__main__":
    gen = EpaillasVFImage(
        project_name="epaillasvf",
        version="0.0.1",
        workdir_def=containers_path,
        workdir_sif=images_path,
    )
    gen.pipeline()
    gen.to_sif()
    gen.upload(drive.drive_service(), overwrite=False)
