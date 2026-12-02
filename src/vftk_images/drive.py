"""Upload and manage the VFTK Apptainer images hosted on Google Drive.

The images are stored in a single Drive folder. Each ``.sif`` file is
uploaded with its sha256 stored in the file ``appProperties`` and is shared
as "anyone with the link can read", so ``voidfindertk`` can download it with
``gdown`` and verify it with the sha256.

Authentication uses an OAuth "Desktop app" client. Download its
``credentials.json`` from the Google Cloud console (APIs & Services >
Credentials) with the Google Drive API enabled. The first call opens a
browser to authorize the account; the resulting token is saved to
``token.json`` and reused afterwards.
"""

import hashlib
import pathlib

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload


def sha256sum(filepath, buffer_size=65536):
    """Compute the sha256 hex digest of a file.

    Parameters
    ----------
    filepath : str or pathlib.Path
        Path to the file.
    buffer_size : int, optional
        Size of the chunks read from the file.

    Returns
    -------
    str
        Hexadecimal sha256 digest.
    """
    hash_ = hashlib.sha256()
    with open(filepath, "rb") as f:
        for data in iter(lambda: f.read(buffer_size), b""):
            hash_.update(data)
    return hash_.hexdigest()


def drive_service(
    credentials_file="credentials.json",
    token_file="token.json",
    scopes=("https://www.googleapis.com/auth/drive",),
):
    """Build an authenticated Google Drive v3 service.

    Parameters
    ----------
    credentials_file : str or pathlib.Path, optional
        OAuth client secrets file of a "Desktop app" client.
    token_file : str or pathlib.Path, optional
        File where the user token is cached between runs.
    scopes : tuple of str, optional
        OAuth scopes requested.

    Returns
    -------
    googleapiclient.discovery.Resource
        Drive v3 service.
    """
    token_file = pathlib.Path(token_file)
    scopes = list(scopes)

    creds = (
        Credentials.from_authorized_user_file(str(token_file), scopes)
        if token_file.is_file()
        else None
    )

    if creds is None or not creds.valid:
        if creds is not None and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(
                str(credentials_file), scopes
            )
            creds = flow.run_local_server(port=0, prompt="select_account")
        token_file.write_text(creds.to_json())

    return build("drive", "v3", credentials=creds)


def list_images(service, folder_id="1h3y7n2ePFYEt46CbVtiozbVginn5aSn1"):
    """List the images stored in the Drive folder.

    Parameters
    ----------
    service : googleapiclient.discovery.Resource
        Drive v3 service, see :func:`drive_service`.
    folder_id : str, optional
        Id of the Drive folder that hosts the images.

    Returns
    -------
    list of dict
        One dict per file with keys ``name``, ``id``, ``size`` and
        ``sha256`` (``None`` if the file was not uploaded with this module).
    """
    response = service.files().list(
        q=f"'{folder_id}' in parents and trashed = false",
        fields="files(id, name, size, appProperties)",
        orderBy="name",
    ).execute()

    return [
        {
            "name": f["name"],
            "id": f["id"],
            "size": int(f.get("size", 0)),
            "sha256": f.get("appProperties", {}).get("sha256"),
        }
        for f in response.get("files", [])
    ]


def upload_image(
    service,
    sif_path,
    folder_id="1h3y7n2ePFYEt46CbVtiozbVginn5aSn1",
    overwrite=False,
):
    """Upload a ``<name>_<version>.sif`` image to the Drive folder.

    Parameters
    ----------
    service : googleapiclient.discovery.Resource
        Drive v3 service, see :func:`drive_service`.
    sif_path : str or pathlib.Path
        Path to the ``.sif`` image, named ``<name>_<version>.sif``.
    folder_id : str, optional
        Id of the Drive folder that hosts the images.
    overwrite : bool, optional
        If an image with the same name already exists, replace its content
        (keeping the same Drive id) instead of raising.

    Returns
    -------
    dict
        Keys ``name``, ``version``, ``id`` and ``sha256``: the arguments
        expected by ``voidfindertk.environments.images.SingleImage``.

    Raises
    ------
    ValueError
        If ``sif_path`` is not a ``<name>_<version>.sif`` file.
    FileExistsError
        If the image already exists in the folder and ``overwrite`` is False.
    """
    sif_path = pathlib.Path(sif_path)
    if not sif_path.is_file() or sif_path.suffix != ".sif":
        raise ValueError(f"{sif_path} is not an existing .sif file")
    if "_" not in sif_path.stem:
        raise ValueError(f"{sif_path.name} should be named <name>_<version>.sif")

    name, version = sif_path.stem.rsplit("_", 1)
    sha256 = sha256sum(sif_path)

    existing = [
        img for img in list_images(service, folder_id=folder_id)
        if img["name"] == sif_path.name
    ]
    if existing and not overwrite:
        raise FileExistsError(
            f"{sif_path.name} already exists in the Drive folder "
            f"(id {existing[0]['id']}). Use a new version or overwrite=True."
        )

    media = MediaFileUpload(
        str(sif_path), mimetype="application/octet-stream", resumable=True
    )
    metadata = {"appProperties": {"sha256": sha256}}

    if existing:
        file_id = service.files().update(
            fileId=existing[0]["id"], body=metadata, media_body=media,
            fields="id",
        ).execute()["id"]
    else:
        metadata.update({"name": sif_path.name, "parents": [folder_id]})
        file_id = service.files().create(
            body=metadata, media_body=media, fields="id"
        ).execute()["id"]

    # gdown needs the file readable by anyone with the link
    service.permissions().create(
        fileId=file_id, body={"type": "anyone", "role": "reader"}
    ).execute()

    return {"name": name, "version": version, "id": file_id, "sha256": sha256}
