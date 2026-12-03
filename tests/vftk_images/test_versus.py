import pathlib
import subprocess
import tempfile

from vftk_images.versus import VersusImage

# Small periodic box with an empty sphere: VERSUS must find it.
SCRIPT = """
import numpy as np
from VERSUS import SphericalVoids
rng = np.random.default_rng(0)
xyz = rng.uniform(0, 200, (100_000, 3))
xyz = xyz[np.linalg.norm(xyz - 100, axis=1) > 25]
vf = SphericalVoids(data_positions=xyz, boxsize=[200.] * 3,
                    boxcenter=[100.] * 3, cellsize=4.)
vf.run_voidfinding(np.arange(40, 9, -2), threads=2)
i = np.argmax(vf.radius)
assert np.allclose(vf.position[i], 100, atol=5), vf.position[i]
assert abs(vf.radius[i] - 25) < 5, vf.radius[i]
"""


def test_versus_image():

    with tempfile.TemporaryDirectory() as tempdir:

        tempdir = pathlib.Path(tempdir)

        gen = VersusImage(
            project_name="versus",
            version="0.0.1",
            workdir_def=tempdir,
            workdir_sif=tempdir,
        )

        gen.pipeline()
        gen.to_sif()

        sif = str(tempdir / "versus_0.0.1.sif")

        subprocess.run(["apptainer", "test", sif], check=True)

        subprocess.run(
            ["apptainer", "exec", "--pwd", "/tmp", sif,
             "/opt/python/bin/python", "-c", SCRIPT],
            check=True,
        )
