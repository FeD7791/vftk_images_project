# vftk-images

Builds the [Apptainer](https://apptainer.org/) images used by
[VoidFinderToolkit](https://github.com/FeD7791/voidFinderProject)
(`voidfindertk`) to run each void finder in its own environment. Each
image is built from a fork of the void finder that is pinned to a git
tag. Images are then uploaded to Google Drive, where `voidfindertk`
downloads them and checks their sha256.

```text
fork + tag  ──►  <vf>.py (GenerateImage)  ──►  .def  ──►  .sif  ──►  Google Drive
(repositories.toml)                                                  │
                                         voidfindertk FileImages ◄───┘ (id + sha256)
```

## Images

| Image        | Fork                                                | Tag      |
|--------------|-----------------------------------------------------|----------|
| `sparkling`  | https://gitlab.com/FeD7791/vftk-sparkling           | `v0.0.1` |
| `popcorn`    | https://gitlab.com/FeD7791/vftk-popcorn-void-finder | `v0.0.1` |
| `revolver`   | https://github.com/FeD7791/Revolver                 | `v0.0.1` |
| `epaillasvf` | https://github.com/FeD7791/voidfinder               | `v0.0.1` |
| `zobov`      | https://github.com/FeD7791/zobov_legacy             | `v0.0.1` |
| `avism`      | https://github.com/FeD7791/VFTK-AVISM               | `v0.0.1` |
| `pylians`    | https://github.com/FeD7791/VFTK-Pylians3            | `v0.0.1` |
| `versus`     | https://github.com/FeD7791/VFTK-VERSUS              | `v0.0.1` |

The source of truth is
[`src/vftk_images/repositories.toml`](src/vftk_images/repositories.toml).

## Layout

```text
src/vftk_images/
├── core/
│   ├── def_scheeme.py              # GenerateImage: builds the .def section by section
│   ├── util.py                     # helpers that write to the .def file
│   └── python_util.py              # native Python venv inside the image
├── <vf>.py                         # one generator per void finder (pipeline + __main__)
├── containers/<vf>_<version>.def   # generated definition files (versioned)
├── images/<vf>_<version>.sif       # built images (git ignored)
├── repositories.toml               # fork url and tag of each void finder
└── drive.py                        # upload / list images in Google Drive
tests/vftk_images/                  # build + run tests of each image
```

## Requirements

- Python >= 3.13 and [uv](https://docs.astral.sh/uv/) (or a venv with
  `attrs`, `google-api-python-client`, `google-auth-oauthlib`, `pytest`).
- Apptainer >= 1.3 with `--fakeroot` enabled for your user.
- Internet access during the build (apt, PyPI and git clones).

```bash
uv sync
```

## Building an image

Every `<vf>.py` builds its image when run as a script: it writes the `.def`,
builds the `.sif` and uploads it to Drive.

```bash
uv run python -m vftk_images.versus
```

To only generate the definition file and build the image, without
uploading it:

```python
from vftk_images.versus import VersusImage, containers_path, images_path

gen = VersusImage(
    project_name="versus",
    version="0.0.1",
    workdir_def=containers_path,
    workdir_sif=images_path,
)
gen.pipeline()   # writes containers/versus_0.0.1.def
gen.to_sif()     # apptainer build --fakeroot -> images/versus_0.0.1.sif
```

Builds can take several minutes, because some void finders compile their
dependencies from source.

## Uploading to Google Drive

`drive.py` uses an OAuth "Desktop app" client:

1. In the Google Cloud console, enable the Google Drive API and download
   the client secrets as `credentials.json` into the repository root.
2. The first upload opens a browser to authorize the account. The token is
   cached in `token.json`.

Both files are git ignored. Never commit them.

```python
from vftk_images import drive

info = gen.upload(drive.drive_service(), overwrite=False)
# {"name": ..., "version": ..., "id": ..., "sha256": ...}
```

The file is shared as "anyone with the link can read" and stores its
sha256 in `appProperties`. Copy `id` and `sha256` into
`voidfindertk/environments/images.py` (`FileImages.<vf>_<version>`).

## Adding a new void finder

1. Fork the void finder, tag the version (e.g. `v0.0.1`) and push the tag.
2. Add the fork and tag to `repositories.toml`.
3. Create `src/vftk_images/<vf>.py` with a `GenerateImage` subclass, using
   an existing one as a template (`pylians.py`, `epaillasvf.py`, `versus.py`):
   - Pin the versions of all dependencies. For git dependencies, pin a
     commit.
   - Do not use `-march=native`, so the image runs on any x86_64 CPU.
   - Use the `%runscript` `exec "$@"` with no `cd`, because the toolkit
     runs in its own working directory.
   - Make `%test` check at least that the void finder imports or runs.
4. Add `tests/vftk_images/test_<vf>.py`. It should run `apptainer test`
   and a synthetic case: a uniform box with an empty sphere that the void
   finder must find.
5. Build, test and upload. Then register the image in `voidfindertk`.

The full procedure, including the toolkit side, is in the voidfindertk
guide: `docs/guide/adapting_void_finder.rst`.

## Tests

```bash
uv run pytest tests/vftk_images/test_versus.py
```

Image tests build the image in a temporary directory, so they are slow and
need Apptainer.

## Inspecting an image

```bash
apptainer inspect --labels src/vftk_images/images/versus_0.0.1.sif   # fork and tag
apptainer test src/vftk_images/images/versus_0.0.1.sif
apptainer shell src/vftk_images/images/versus_0.0.1.sif
```

`apptainer shell` on a `.sif` may need `squashfuse` (`sudo apt install squashfuse`).
