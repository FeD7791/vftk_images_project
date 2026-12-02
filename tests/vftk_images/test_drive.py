import hashlib
from unittest import mock

import pytest

from vftk_images import drive


def _service(existing):
    service = mock.MagicMock()
    service.files().list().execute.return_value = {"files": existing}
    service.files().create().execute.return_value = {"id": "new-id"}
    service.files().update().execute.return_value = {"id": "old-id"}
    return service


def test_sha256sum(tmp_path):
    f = tmp_path / "a.sif"
    f.write_bytes(b"vftk")
    assert drive.sha256sum(f) == hashlib.sha256(b"vftk").hexdigest()


def test_upload_image_new(tmp_path):
    sif = tmp_path / "sparkling_0.0.2.sif"
    sif.write_bytes(b"image")
    service = _service(existing=[])

    out = drive.upload_image(service, sif, folder_id="folder")

    assert out == {
        "name": "sparkling",
        "version": "0.0.2",
        "id": "new-id",
        "sha256": hashlib.sha256(b"image").hexdigest(),
    }
    body = service.files().create.call_args.kwargs["body"]
    assert body["parents"] == ["folder"]
    assert body["appProperties"]["sha256"] == out["sha256"]
    service.permissions().create.assert_called_with(
        fileId="new-id", body={"type": "anyone", "role": "reader"}
    )


def test_upload_image_existing(tmp_path):
    sif = tmp_path / "sparkling_0.0.2.sif"
    sif.write_bytes(b"image")
    service = _service(
        existing=[{"name": "sparkling_0.0.2.sif", "id": "old-id"}]
    )

    with pytest.raises(FileExistsError):
        drive.upload_image(service, sif)

    out = drive.upload_image(service, sif, overwrite=True)
    assert out["id"] == "old-id"


def test_list_images():
    service = _service(
        existing=[
            {"name": "a_1.sif", "id": "1", "size": "10",
             "appProperties": {"sha256": "abc"}},
            {"name": "b_1.sif", "id": "2"},
        ]
    )
    assert drive.list_images(service) == [
        {"name": "a_1.sif", "id": "1", "size": 10, "sha256": "abc"},
        {"name": "b_1.sif", "id": "2", "size": 0, "sha256": None},
    ]
