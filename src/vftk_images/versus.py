import pathlib
import tomllib

import attrs

from . import drive
from .core import GenerateImage

containers_path = pathlib.Path(__file__).parent.absolute() / "containers"
images_path = pathlib.Path(__file__).parent.absolute() / "images"
repositories_path = pathlib.Path(__file__).parent.absolute() / "repositories.toml"

# VERSUS depends on unpinned git versions of pyrecon (and pyrecon on pmesh),
# so the commits used to build the image are fixed here.
PMESH = "git+https://github.com/MP-Gadget/pmesh@da7b574ab930836fac2410394592d62f3f04a68d"
PYRECON = "git+https://github.com/cosmodesi/pyrecon@c9b60a631fec39828da2cbed2ce2de5e98eb10ac"


@attrs.define
class VersusImage(GenerateImage):

    def pipeline(self):
        """Build the complete VERSUS Apptainer image."""

        repository = tomllib.loads(repositories_path.read_text())["versus"]

        self.add_post_env_vars(
            {"DEBIAN_FRONTEND":"noninteractive"}
        )
        self.add_build_tools()

        # MPI and FFTW are needed to build pmesh (pfft-python) and mpi4py.
        self.system_libraries(
            libraries={
                "libopenmpi-dev": None,
                "openmpi-bin": None,
                "libfftw3-dev": None,
            }
        )

        self.add_native_python() # 3.10 for ubuntu 22.04

        self.add_python_lib(
            {
                "numpy": "1.26.4",
                "scipy": "1.13.1",
                "Cython": "3.0.11",
                "astropy": "6.1.7",
                "pyFFTW": "0.14.0",
                "mpi4py": "4.0.3",
                "psutil": "6.1.1",
                "setuptools": "75.8.0",
                "wheel": "0.45.1",
            }
        )

        self.git_clone(
            repository_url=repository["url"],
            branch=repository["version"],
            destination="/opt/versus",
        )

        # Without build isolation the extensions are compiled against the
        # numpy installed above (VERSUS requires numpy<2).
        self.compile_source(
            commands=[
                "/opt/python/bin/pip install --no-build-isolation mpsort pfft-python",
                f"/opt/python/bin/pip install --no-build-isolation {PMESH}",
                f"/opt/python/bin/pip install --no-build-isolation {PYRECON}",
                "cd /opt/versus",
                "/opt/python/bin/pip install --no-build-isolation --no-deps .",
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
                "cd /tmp && /opt/python/bin/python -c 'from VERSUS import SphericalVoids; from VERSUS.meshbuilder import DensityMesh'",
            ]
        )


if __name__ == "__main__":
    gen = VersusImage(
        project_name="versus",
        version="0.0.1",
        workdir_def=containers_path,
        workdir_sif=images_path,
    )
    gen.pipeline()
    gen.to_sif()
    gen.upload(drive.drive_service(), overwrite=False)
