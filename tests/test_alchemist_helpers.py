import concurrent.futures
import json
import logging
import shutil
import subprocess
import tempfile

from pathlib import Path
from types import SimpleNamespace

import pytest

import alchemist


def test_format_archival_object_creators_display_handles_empty():
    ao = {"linked_agents": []}
    result = alchemist.format_archival_object_creators_display(ao)
    assert result == {}


def test_format_archival_object_dates_display_handles_empty():
    ao = {"dates": []}
    result = alchemist.format_archival_object_dates_display(ao)
    assert result == []


def test_format_archival_object_extents_display_handles_empty():
    ao = {"extents": []}
    result = alchemist.format_archival_object_extents_display(ao)
    assert result == []


def test_format_archival_object_subjects_display_handles_empty():
    ao = {"subjects": []}
    result = alchemist.format_archival_object_subjects_display(ao)
    assert result == {}


def test_format_archival_object_notes_display_handles_empty():
    ao = {"notes": []}
    result = alchemist.format_archival_object_notes_display(ao)
    assert result == {}


def test_has_valid_sequence_indicators():
    # Contiguous, base only
    files = [
        "foo_001_01.tif",
        "foo_001_02.tif",
        "foo_001_03.tif",
    ]
    assert alchemist.has_valid_sequence_indicators(files) is True

    # Contiguous, r/v only, both present for each
    files = [
        "foo_001_01r.tif",
        "foo_001_01v.tif",
        "foo_001_02r.tif",
        "foo_001_02v.tif",
    ]
    assert alchemist.has_valid_sequence_indicators(files) is True

    # Not contiguous (gap)
    files = [
        "foo_001_01.tif",
        "foo_001_03.tif",
    ]
    assert alchemist.has_valid_sequence_indicators(files) is False

    # r/v present but not both for a number
    files = [
        "foo_001_01r.tif",
        "foo_001_02v.tif",
    ]
    assert alchemist.has_valid_sequence_indicators(files) is False

    # r/v present and base present for a number
    files = [
        "foo_001_01r.tif",
        "foo_001_01v.tif",
        "foo_001_01.tif",
    ]
    assert alchemist.has_valid_sequence_indicators(files) is False

    # r/v for one, base for another (should be fine)
    files = [
        "foo_001_01r.tif",
        "foo_001_01v.tif",
        "foo_001_02.tif",
    ]
    assert alchemist.has_valid_sequence_indicators(files) is True

    # Not enough digits
    files = [
        "foo_001_1.tif",
        "foo_001_2.tif",
    ]
    assert alchemist.has_valid_sequence_indicators(files) is True

    # Not enough components
    files = [
        "foo01.tif",
        "foo02.tif",
    ]
    assert alchemist.has_valid_sequence_indicators(files) is False


def test_is_archival_object_eligible_for_publication_true():
    ao = {
        "publish": True,
        "restrictions_apply": False,
        "has_unpublished_ancestor": False,
        "title": "Test Title",
        "uri": "test-uri",
    }
    assert alchemist.is_archival_object_eligible_for_publication(ao, "pipeline") is True


def test_is_archival_object_eligible_for_publication_false():
    alchemist.config = lambda key, **kwargs: (
        "https://archivesspace.example.edu"
        if key == "ARCHIVESSPACE_STAFF_URL"
        else kwargs.get("default")
    )
    ao = {
        "publish": False,
        "restrictions_apply": True,
        "has_unpublished_ancestor": False,
        "title": "Test Title",
        "uri": "test-uri",
    }
    assert (
        alchemist.is_archival_object_eligible_for_publication(ao, "pipeline") is False
    )


def test_is_archival_object_eligible_for_publication_true_with_only_unpublished_file_versions():
    # Distillery attaches its own file_versions (OCFL inventory copies) to
    # the same digital_object, always unpublished -- these must not be
    # mistaken for previously-published web access files.
    ao = {
        "publish": True,
        "has_unpublished_ancestor": False,
        "title": "Test Title",
        "uri": "test-uri",
        "instances": [
            {
                "digital_object": {
                    "ref": "/repositories/2/digital_objects/1",
                    "_resolved": {
                        "title": "Test Title",
                        "file_versions": [
                            {
                                "file_uri": "file:///preservation/path/inventory.json",
                                "use_statement": "OCFL-Object-Inventory",
                                "publish": False,
                            }
                        ],
                    },
                }
            }
        ],
    }
    assert (
        alchemist.is_archival_object_eligible_for_publication(ao, "publication") is True
    )


def test_is_archival_object_eligible_for_publication_false_with_published_file_versions(
    monkeypatch,
):
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: (
            "https://archivesspace.example.edu"
            if key == "ARCHIVESSPACE_STAFF_URL"
            else kwargs.get("default")
        ),
    )
    ao = {
        "publish": True,
        "has_unpublished_ancestor": False,
        "title": "Test Title",
        "uri": "test-uri",
        "instances": [
            {
                "digital_object": {
                    "ref": "/repositories/2/digital_objects/1",
                    "_resolved": {
                        "title": "Test Title",
                        "file_versions": [
                            {
                                "file_uri": "https://example.com/image.tif",
                                "use_statement": "Web-Access",
                                "publish": True,
                            }
                        ],
                    },
                }
            }
        ],
    }
    assert (
        alchemist.is_archival_object_eligible_for_publication(ao, "publication")
        is False
    )


def test_is_archival_object_eligible_for_metadata_update_false_with_no_digital_object(
    monkeypatch,
):
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: (
            "https://archivesspace.example.edu"
            if key == "ARCHIVESSPACE_STAFF_URL"
            else kwargs.get("default")
        ),
    )
    ao = {
        "title": "Test Title",
        "uri": "test-uri",
        "instances": [],
    }
    assert alchemist.is_archival_object_eligible_for_metadata_update(ao) is False


def test_is_archival_object_eligible_for_metadata_update_false_with_only_unpublished_file_versions(
    monkeypatch,
):
    # An archival object can have a Distillery-minted ARK and a
    # digital_object with only preservation (OCFL inventory) file_versions,
    # never having gone through Alchemist's `files`/`publication` target --
    # there is no manifest.json in S3 yet to update.
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: (
            "https://archivesspace.example.edu"
            if key == "ARCHIVESSPACE_STAFF_URL"
            else kwargs.get("default")
        ),
    )
    ao = {
        "title": "Test Title",
        "uri": "test-uri",
        "instances": [
            {
                "digital_object": {
                    "ref": "/repositories/2/digital_objects/1",
                    "_resolved": {
                        "title": "Test Title",
                        "file_versions": [
                            {
                                "file_uri": "file:///preservation/path/inventory.json",
                                "use_statement": "OCFL-Object-Inventory",
                                "publish": False,
                            }
                        ],
                    },
                }
            }
        ],
    }
    assert alchemist.is_archival_object_eligible_for_metadata_update(ao) is False


def test_is_archival_object_eligible_for_metadata_update_true_with_published_file_versions():
    ao = {
        "title": "Test Title",
        "uri": "test-uri",
        "instances": [
            {
                "digital_object": {
                    "ref": "/repositories/2/digital_objects/1",
                    "_resolved": {
                        "title": "Test Title",
                        "file_versions": [
                            {
                                "file_uri": "https://example.com/image.tif",
                                "use_statement": "Web-Access",
                                "publish": True,
                            }
                        ],
                    },
                }
            }
        ],
    }
    assert alchemist.is_archival_object_eligible_for_metadata_update(ao) is True


def test_is_archival_object_eligible_for_metadata_update_false_with_multiple_digital_objects(
    monkeypatch,
):
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: (
            "https://archivesspace.example.edu"
            if key == "ARCHIVESSPACE_STAFF_URL"
            else kwargs.get("default")
        ),
    )
    ao = {
        "title": "Test Title",
        "uri": "test-uri",
        "instances": [
            {"digital_object": {"ref": "/repositories/2/digital_objects/1"}},
            {"digital_object": {"ref": "/repositories/2/digital_objects/2"}},
        ],
    }
    assert alchemist.is_archival_object_eligible_for_metadata_update(ao) is False


def test_is_publication_file_supported_true():
    assert alchemist.is_publication_file_supported(Path("foo.tiff")) is True


def test_is_publication_file_supported_false():
    assert alchemist.is_publication_file_supported(Path("foo.unsupported")) is False


def test_update_external_ark_url_posts_when_changed(patch_fake_archivesspace):
    archival_object = {
        "uri": "/repositories/2/archival_objects/1",
        "component_id": "aspace_1",
        "external_ark_url": "https://digital.example.edu/ark:99999/abc123x",
        "lock_version": 3,
    }
    patch_fake_archivesspace["archival_objects_by_uri"][archival_object["uri"]] = {
        "external_ark_url": "",
        "lock_version": 3,
    }

    alchemist.update_external_ark_url(archival_object)

    assert patch_fake_archivesspace["posts"] == [
        (archival_object["uri"], {**archival_object, "lock_version": 3})
    ]


def test_update_external_ark_url_raises_when_not_saved(monkeypatch):
    archival_object = {
        "uri": "/repositories/2/archival_objects/1",
        "component_id": "aspace_1",
        "external_ark_url": "https://digital.example.edu/ark:99999/abc123x",
    }
    monkeypatch.setattr(
        alchemist.cascflow,
        "archivesspace_get",
        lambda uri: SimpleNamespace(json=lambda: {"external_ark_url": ""}),
    )
    monkeypatch.setattr(alchemist.cascflow, "archivesspace_post", lambda *args: None)

    with pytest.raises(RuntimeError, match="NOT SAVED"):
        alchemist.update_external_ark_url(archival_object)


def test_update_external_ark_url_copies_saved_lock_version(monkeypatch):
    archival_object = {
        "uri": "/repositories/2/archival_objects/1",
        "component_id": "aspace_1",
        "external_ark_url": "https://digital.example.edu/ark:99999/abc123x",
        "lock_version": 3,
    }
    stored = {"external_ark_url": "", "lock_version": 3}

    def fake_post(uri, payload):
        stored.update(payload)
        stored["lock_version"] += 1

    monkeypatch.setattr(
        alchemist.cascflow,
        "archivesspace_get",
        lambda uri: SimpleNamespace(json=lambda: dict(stored)),
    )
    monkeypatch.setattr(alchemist.cascflow, "archivesspace_post", fake_post)

    alchemist.update_external_ark_url(archival_object)

    assert archival_object["lock_version"] == 4


def test_update_external_ark_url_skips_post_when_unchanged(monkeypatch):
    archival_object = {
        "uri": "/repositories/2/archival_objects/1",
        "component_id": "aspace_1",
        "external_ark_url": "https://digital.example.edu/ark:99999/abc123x",
    }
    post_calls = []

    monkeypatch.setattr(
        alchemist.cascflow,
        "archivesspace_get",
        lambda uri: SimpleNamespace(
            json=lambda: {
                "external_ark_url": "https://digital.example.edu/ark:99999/abc123x"
            }
        ),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "archivesspace_post",
        lambda uri, payload: post_calls.append((uri, payload)),
    )

    alchemist.update_external_ark_url(archival_object)

    assert post_calls == []


def test_publish_archival_object_access_files_syncs_to_ark_path(monkeypatch):
    build_directory = tempfile.TemporaryDirectory()
    archival_object = {
        "component_id": "aspace_1",
        "external_ark_url": "https://digital.example.edu/ark:99999/abc123x",
    }
    arrangement = {"collection_id": "collection_1"}
    commands = []

    access_path = Path(build_directory.name, "collection_1", "aspace_1")
    access_path.mkdir(parents=True)
    (access_path / "1.ptif.metadata.json").write_text(
        json.dumps({"width": 4096, "height": 4096, "pages": 5, "tilesize": 256})
    )
    (access_path / "2.ptif.metadata.json").write_text(
        json.dumps({"width": 2048, "height": 1024, "pages": 4, "tilesize": 256})
    )
    (access_path / "3.ptif.metadata.json").write_text(
        json.dumps({"width": 512, "height": 512, "pages": 2, "tilesize": 256})
    )

    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "OUR_NMA": "digital.example.edu",
            "S5CMD_CMD": "s5cmd",
            "ALCHEMIST_BUCKET": "bucket-name",
            "AWS_ACCESS_KEY_ID": "access",
            "AWS_SECRET_ACCESS_KEY": "secret",
        }.get(key, kwargs.get("default")),
    )

    def fake_run(cmd, **kwargs):
        commands.append((cmd, kwargs))
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(alchemist.subprocess, "run", fake_run)

    copy_calls = []

    class FakeS3Client:
        def copy_object(self, **kwargs):
            copy_calls.append(kwargs)

        def list_objects_v2(self, **kwargs):
            return {}

    monkeypatch.setattr(
        alchemist.boto3, "client", lambda *args, **kwargs: FakeS3Client()
    )

    alchemist.publish_archival_object_access_files(
        build_directory, archival_object, arrangement
    )

    assert len(commands) == 1
    command, kwargs = commands[0]
    assert command == [
        "s5cmd",
        "sync",
        "--exclude",
        "*.metadata.json",
        "--exclude",
        "*.mp4",
        "--exclude",
        "*.pdf",
        build_directory.name + "/collection_1/aspace_1/*",
        "s3://bucket-name/ark:99999/abc123x/",
    ]
    assert kwargs["env"]["AWS_ACCESS_KEY_ID"] == "access"
    assert kwargs["env"]["AWS_SECRET_ACCESS_KEY"] == "secret"
    assert kwargs["capture_output"] is True
    assert kwargs["check"] is True
    assert kwargs["text"] is True

    # threaded dispatch means completion order isn't guaranteed; sort by Key
    assert sorted(copy_calls, key=lambda call: call["Key"]) == [
        {
            "Bucket": "bucket-name",
            "Key": "ark:99999/abc123x/1.ptif",
            "CopySource": {"Bucket": "bucket-name", "Key": "ark:99999/abc123x/1.ptif"},
            "Metadata": {
                "width": "4096",
                "height": "4096",
                "pages": "5",
                "tilesize": "256",
            },
            "MetadataDirective": "REPLACE",
            "ContentType": "image/tiff",
        },
        {
            "Bucket": "bucket-name",
            "Key": "ark:99999/abc123x/2.ptif",
            "CopySource": {"Bucket": "bucket-name", "Key": "ark:99999/abc123x/2.ptif"},
            "Metadata": {
                "width": "2048",
                "height": "1024",
                "pages": "4",
                "tilesize": "256",
            },
            "MetadataDirective": "REPLACE",
            "ContentType": "image/tiff",
        },
        {
            "Bucket": "bucket-name",
            "Key": "ark:99999/abc123x/3.ptif",
            "CopySource": {"Bucket": "bucket-name", "Key": "ark:99999/abc123x/3.ptif"},
            "Metadata": {
                "width": "512",
                "height": "512",
                "pages": "2",
                "tilesize": "256",
            },
            "MetadataDirective": "REPLACE",
            "ContentType": "image/tiff",
        },
    ]


def test_publish_archival_object_access_files_copies_media_with_headers(
    monkeypatch,
):
    build_directory = tempfile.TemporaryDirectory()
    archival_object = {
        "component_id": "aspace_1",
        "external_ark_url": "https://digital.example.edu/ark:99999/abc123x",
    }
    access_path = Path(build_directory.name, "collection_1", "aspace_1")
    access_path.mkdir(parents=True)
    for name in ["0002.mp4", "0001.mp4", "thumbnail.webp", "index.html"]:
        (access_path / name).write_bytes(b"")
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "OUR_NMA": "digital.example.edu",
            "S5CMD_CMD": "s5cmd",
            "ALCHEMIST_BUCKET": "bucket-name",
            "AWS_ACCESS_KEY_ID": "access",
            "AWS_SECRET_ACCESS_KEY": "secret",
        }.get(key, kwargs.get("default")),
    )
    commands = []
    monkeypatch.setattr(
        alchemist.subprocess,
        "run",
        lambda cmd, **kwargs: commands.append(cmd) or SimpleNamespace(stdout=""),
    )
    monkeypatch.setattr(
        alchemist.boto3,
        "client",
        lambda *args, **kwargs: SimpleNamespace(list_objects_v2=lambda **kwargs: {}),
    )

    alchemist.publish_archival_object_access_files(
        build_directory, archival_object, {"collection_id": "collection_1"}
    )

    assert commands[0][:2] == ["s5cmd", "sync"]
    assert commands[1:] == [
        [
            "s5cmd",
            "cp",
            "--content-type",
            "video/mp4",
            "--content-disposition",
            f'inline; filename="ark_99999_abc123x_{name}"',
            (access_path / name).as_posix(),
            f"s3://bucket-name/ark:99999/abc123x/{name}",
        ]
        for name in ["0001.mp4", "0002.mp4"]
    ]


@pytest.mark.parametrize(
    "sequence_indicator, suffix, filename",
    [("0001", ".mp4", "0001.mp4"), ("0002", ".MP4", "0002.mp4"), ("0001", ".PDF", "0001.pdf")],
)
def test_get_published_media_filename(sequence_indicator, suffix, filename):
    assert (
        alchemist.get_published_media_filename(sequence_indicator, suffix) == filename
    )


def test_get_media_content_disposition_names_the_download_after_the_key():
    assert (
        alchemist.get_media_content_disposition("ark:77914/39394p", "0001.mp4")
        == 'inline; filename="ark_77914_39394p_0001.mp4"'
    )


@pytest.mark.parametrize(
    "width, height, expected_pages",
    [
        (4096, 4096, 5),
        (256, 256, 1),
        (100, 50, 1),
        (10000, 256, 7),
    ],
)
def test_calculate_pyramid_pages(width, height, expected_pages):
    assert alchemist.calculate_pyramid_pages(width, height) == expected_pages


def test_create_pyramid_tiff_writes_metadata_sidecar(monkeypatch, tmp_path):
    build_directory = SimpleNamespace(name=str(tmp_path))
    filepath = tmp_path / "source.tiff"
    filepath.write_bytes(b"")
    archival_object = {"component_id": "aspace_1"}
    arrangement = {"collection_id": "collection_1"}
    Path(tmp_path, "collection_1", "aspace_1").mkdir(parents=True)

    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "MAGICK_CMD": "magick",
            "VIPS_CMD": "vips",
        }.get(key, kwargs.get("default")),
    )

    def fake_run(cmd, **kwargs):
        if "identify" in cmd:
            return SimpleNamespace(stdout="TIFF*4096*4096")
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(alchemist.subprocess, "run", fake_run)

    alchemist.create_pyramid_tiff(
        build_directory, filepath, archival_object, arrangement, "1"
    )

    metadata_file = Path(tmp_path, "collection_1", "aspace_1", "1.ptif.metadata.json")
    assert json.loads(metadata_file.read_text()) == {
        "width": 4096,
        "height": 4096,
        "pages": 5,
        "tilesize": 256,
    }


def test_create_pyramid_tiff_uses_first_frame_of_multiframe_image(
    monkeypatch, tmp_path
):
    """Multi-page TIFFs make `magick identify` report one line per frame."""
    build_directory = SimpleNamespace(name=str(tmp_path))
    filepath = tmp_path / "source.tiff"
    filepath.write_bytes(b"")
    archival_object = {"component_id": "aspace_1"}
    arrangement = {"collection_id": "collection_1"}
    Path(tmp_path, "collection_1", "aspace_1").mkdir(parents=True)

    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "MAGICK_CMD": "magick",
            "VIPS_CMD": "vips",
        }.get(key, kwargs.get("default")),
    )

    def fake_run(cmd, **kwargs):
        if "identify" in cmd:
            # vips reads the first frame, so its dimensions are the ones we want
            return SimpleNamespace(stdout="TIFF*4096*4096\nTIFF*200*150\n")
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(alchemist.subprocess, "run", fake_run)

    alchemist.create_pyramid_tiff(
        build_directory, filepath, archival_object, arrangement, "1"
    )

    metadata_file = Path(tmp_path, "collection_1", "aspace_1", "1.ptif.metadata.json")
    assert json.loads(metadata_file.read_text()) == {
        "width": 4096,
        "height": 4096,
        "pages": 5,
        "tilesize": 256,
    }


def test_generate_archival_object_page_builds_ark_manifest_url(monkeypatch, tmp_path):
    arrangement = {
        "collection_id": "collection_1",
        "collection_uri": "/repositories/2/resources/1",
    }
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test Title",
        "uri": "/repositories/2/archival_objects/1",
        "external_ark_url": "https://digital.example.edu/ark:99999/abc123x",
        "linked_agents": [],
        "dates": [],
        "extents": [],
        "subjects": [],
        "notes": [],
    }
    build_directory = tempfile.TemporaryDirectory()

    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "OUR_NMA": "digital.example.edu",
            "ARCHIVESSPACE_PUBLIC_URL": "https://archivesspace.example.edu",
        }.get(key, kwargs.get("default")),
    )

    class FakeTemplate:
        def render(self, **kwargs):
            return kwargs["iiif_manifest_url"]

    class FakeEnvironment:
        def __init__(self, **kwargs):
            pass

        def get_template(self, name):
            return FakeTemplate()

    monkeypatch.setattr(alchemist.jinja2, "Environment", FakeEnvironment)

    alchemist.generate_archival_object_page(
        build_directory, archival_object, arrangement, mimetype=""
    )

    output_file = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "index.html"
    )
    assert output_file.exists()
    assert (
        output_file.read_text()
        == "https://digital.example.edu/ark:99999/abc123x/manifest.json"
    )


def test_generate_iiif_manifest_sets_id_and_thumbnail_urls(monkeypatch, tmp_path):
    arrangement = {
        "collection_id": "collection_1",
        "collection_title": "Collection 1",
    }
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test Title",
        "external_ark_url": "https://resolver.example.edu/ark:99999/abc123x",
        "linked_agents": [],
        "dates": [],
        "extents": [],
        "subjects": [],
        "notes": [],
    }
    build_directory = tempfile.TemporaryDirectory()
    filepaths = [Path("foo_001_01.tif")]
    sequenced_filepaths = {"0001": Path("foo_001_01.tif")}

    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(alchemist, "has_valid_sequence_indicators", lambda fps: True)

    class FakeFuture:
        def __init__(self, value):
            self._value = value

        def result(self):
            return self._value

    class FakeExecutor:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def submit(self, fn, filepath, archival_object_arg, sequence_indicator_arg):
            return FakeFuture(
                {"@type": "sc:Canvas", "@id": f"canvas:{Path(filepath).stem}"}
            )

    monkeypatch.setattr(alchemist, "ProcessPoolExecutor", FakeExecutor)

    alchemist.generate_iiif_manifest(
        build_directory,
        filepaths,
        archival_object,
        arrangement,
        mimetype="",
        sequenced_filepaths=sequenced_filepaths,
    )

    manifest_path = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text())

    assert (
        manifest["@id"]
        == "https://digital.example.edu/ark:99999/abc123x/manifest.json"
    )
    assert (
        manifest["thumbnail"]["@id"]
        == "https://iiif.example.edu/ark:99999/abc123x/0001/full/200,/0/default.webp"
    )
    assert (
        manifest["thumbnail"]["service"]["@id"]
        == "https://iiif.example.edu/ark:99999/abc123x/0001"
    )


def test_get_published_web_access_url_returns_none_without_digital_object():
    ao = {"instances": []}
    assert alchemist.get_published_web_access_url(ao) is None


def test_get_published_web_access_url_returns_none_without_web_access_file_version():
    ao = {
        "instances": [
            {
                "digital_object": {
                    "_resolved": {
                        "file_versions": [
                            {
                                "file_uri": "file:///preservation/path/inventory.json",
                                "use_statement": "OCFL-Object-Inventory",
                            }
                        ]
                    }
                }
            }
        ]
    }
    assert alchemist.get_published_web_access_url(ao) is None


def test_get_published_web_access_url_returns_legacy_url():
    ao = {
        "instances": [
            {
                "digital_object": {
                    "_resolved": {
                        "file_versions": [
                            {
                                "file_uri": "https://digital.example.edu/collections/collection_1/aspace_1",
                                "use_statement": "Web-Access",
                            }
                        ]
                    }
                }
            }
        ]
    }
    assert (
        alchemist.get_published_web_access_url(ao)
        == "https://digital.example.edu/collections/collection_1/aspace_1"
    )


def test_generate_iiif_manifest_metadata_only_loads_from_ark_key_when_already_migrated(
    monkeypatch,
):
    arrangement = {"collection_id": "collection_1", "collection_title": "Collection 1"}
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test Title",
        "external_ark_url": "https://resolver.example.edu/ark:99999/abc123x",
        "linked_agents": [],
        "dates": [],
        "extents": [],
        "subjects": [],
        "notes": [],
        "instances": [
            {
                "digital_object": {
                    "_resolved": {
                        "file_versions": [
                            {
                                "file_uri": "https://digital.example.edu/ark:99999/abc123x",
                                "use_statement": "Web-Access",
                            }
                        ]
                    }
                }
            }
        ],
    }
    build_directory = tempfile.TemporaryDirectory()

    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "OUR_NMA": "resolver.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
        }.get(key, kwargs.get("default")),
    )

    requested_keys = []

    def fake_s3_get_object(bucket, key):
        requested_keys.append(key)
        return {
            "Body": SimpleNamespace(
                read=lambda: json.dumps(
                    {"@id": "https://old-id-does-not-matter", "sequences": []}
                ).encode()
            )
        }

    monkeypatch.setattr(alchemist.cascflow, "s3_get_object", fake_s3_get_object)

    alchemist.generate_iiif_manifest(
        build_directory,
        [],
        archival_object,
        arrangement,
        mimetype="",
        sequenced_filepaths={},
    )

    assert requested_keys == ["ark:99999/abc123x/manifest.json"]
    manifest_path = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text())
    # already at the ARK key -- @id is left as whatever was already stored
    assert manifest["@id"] == "https://old-id-does-not-matter"


def test_generate_iiif_manifest_metadata_only_migrates_from_legacy_key(monkeypatch):
    arrangement = {"collection_id": "collection_1", "collection_title": "Collection 1"}
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test Title",
        "external_ark_url": "https://resolver.example.edu/ark:99999/abc123x",
        "linked_agents": [],
        "dates": [],
        "extents": [],
        "subjects": [],
        "notes": [],
        "instances": [
            {
                "digital_object": {
                    "_resolved": {
                        "file_versions": [
                            {
                                "file_uri": "https://digital.example.edu/collections/collection_1/aspace_1",
                                "use_statement": "Web-Access",
                            }
                        ]
                    }
                }
            }
        ],
    }
    build_directory = tempfile.TemporaryDirectory()

    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "OUR_NMA": "resolver.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
        }.get(key, kwargs.get("default")),
    )

    requested_keys = []

    def fake_s3_get_object(bucket, key):
        requested_keys.append(key)
        return {
            "Body": SimpleNamespace(
                read=lambda: json.dumps(
                    {
                        "@id": "https://digital.example.edu/collections/collection_1/aspace_1/manifest.json",
                        "sequences": [],
                    }
                ).encode()
            )
        }

    monkeypatch.setattr(alchemist.cascflow, "s3_get_object", fake_s3_get_object)

    alchemist.generate_iiif_manifest(
        build_directory,
        [],
        archival_object,
        arrangement,
        mimetype="",
        sequenced_filepaths={},
    )

    assert requested_keys == ["collections/collection_1/aspace_1/manifest.json"]
    manifest_path = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "manifest.json"
    )
    manifest = json.loads(manifest_path.read_text())
    assert (
        manifest["@id"]
        == "https://digital.example.edu/ark:99999/abc123x/manifest.json"
    )


def test_generate_iiif_manifest_metadata_only_raises_when_manifest_missing_everywhere(
    monkeypatch,
):
    arrangement = {"collection_id": "collection_1", "collection_title": "Collection 1"}
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test Title",
        "external_ark_url": "https://resolver.example.edu/ark:99999/abc123x",
        "linked_agents": [],
        "dates": [],
        "extents": [],
        "subjects": [],
        "notes": [],
        "instances": [],
    }
    build_directory = tempfile.TemporaryDirectory()

    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "OUR_NMA": "resolver.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(alchemist.cascflow, "s3_get_object", lambda bucket, key: None)

    with pytest.raises(FileNotFoundError, match="MANIFEST NOT FOUND IN S3"):
        alchemist.generate_iiif_manifest(
            build_directory,
            [],
            archival_object,
            arrangement,
            mimetype="",
            sequenced_filepaths={},
        )


def test_build_current_file_versions_returns_three_ark_based_entries(monkeypatch):
    arrangement = {"collection_id": "collection_1", "collection_title": "Collection 1"}
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test Title",
        "external_ark_url": "https://resolver.example.edu/ark:99999/abc123x",
    }
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )

    file_versions = alchemist.build_current_file_versions(
        archival_object, arrangement, {"0001": Path("0001.ptif")}
    )

    by_use_statement = {fv["use_statement"]: fv for fv in file_versions}
    assert set(by_use_statement) == {"image-thumbnail", "Persistent-URL", "Web-Access"}
    assert (
        by_use_statement["image-thumbnail"]["file_uri"]
        == "https://iiif.example.edu/ark:99999/abc123x/0001/full/200,/0/default.webp"
    )
    assert (
        by_use_statement["Persistent-URL"]["file_uri"]
        == "https://resolver.example.edu/ark:99999/abc123x"
    )
    assert (
        by_use_statement["Web-Access"]["file_uri"]
        == "https://digital.example.edu/ark:99999/abc123x"
    )


def _migration_archival_object(web_access_url, thumbnail_identifier=None):
    file_versions = [{"file_uri": web_access_url, "use_statement": "Web-Access"}]
    if thumbnail_identifier:
        file_versions.append(
            {
                "file_uri": f"https://iiif.example.edu/{thumbnail_identifier}/full/200,/0/default.webp",
                "use_statement": "image-thumbnail",
            }
        )
    return {
        "component_id": "aspace_1",
        "title": "Test Title",
        "external_ark_url": "https://resolver.example.edu/ark:99999/abc123x",
        "instances": [
            {"digital_object": {"_resolved": {"file_versions": file_versions}}}
        ],
    }


def test_migrate_legacy_s3_object_returns_none_when_already_ark_based(
    monkeypatch,
):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
        }.get(key, kwargs.get("default")),
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    assert result is None


def test_migrate_legacy_s3_object_returns_none_without_web_access_url(
    monkeypatch,
):
    archival_object = {"instances": []}
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
        }.get(key, kwargs.get("default")),
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    assert result is None


def test_migrate_legacy_s3_object_returns_none_without_legacy_derivatives(
    monkeypatch,
):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1"
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow, "s3_list_object_keys", lambda bucket, prefix: []
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    assert result is None


def test_migrate_legacy_s3_object_copies_ptifs_and_writes_markers(monkeypatch):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1",
        thumbnail_identifier="collections/collection_1/aspace_1/0001",
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "collections/collection_1/aspace_1/0001.ptif",
            "collections/collection_1/aspace_1/0001.ptif.metadata.json",
            "collections/collection_1/aspace_1/0002.ptif",
            "collections/collection_1/aspace_1/index.html",
            "collections/collection_1/aspace_1/manifest.json",
        ],
    )
    copy_calls = []
    put_calls = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_copy_object",
        lambda bucket, source_key, dest_key: copy_calls.append((source_key, dest_key)),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_put_object",
        lambda bucket, key, **kwargs: put_calls.append((key, kwargs)),
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    assert result == {
        "0001": Path("0001.ptif"),
        "0002": Path("0002.ptif"),
    }
    assert set(copy_calls) == {
        (
            "collections/collection_1/aspace_1/0001.ptif",
            "ark:99999/abc123x/0001.ptif",
        ),
        (
            "collections/collection_1/aspace_1/0001.ptif.metadata.json",
            "ark:99999/abc123x/0001.ptif.metadata.json",
        ),
        (
            "collections/collection_1/aspace_1/0002.ptif",
            "ark:99999/abc123x/0002.ptif",
        ),
    }
    put_by_key = dict(put_calls)
    assert put_by_key["collections/collection_1/aspace_1/index.html"] == {
        "website_redirect_location": "https://resolver.example.edu/ark:99999/abc123x"
    }
    assert put_by_key["collections/collection_1/aspace_1/manifest.json"] == {
        "website_redirect_location": "https://digital.example.edu/ark:99999/abc123x/manifest.json"
    }
    assert put_by_key["collections/collection_1/aspace_1/0001.ptif"] == {
        "website_redirect_location": "/ark:99999/abc123x/0001.ptif"
    }
    assert put_by_key["collections/collection_1/aspace_1/0002.ptif"] == {
        "website_redirect_location": "/ark:99999/abc123x/0002.ptif"
    }


def test_migrate_legacy_s3_object_renames_to_canonical_indicator_filenames(
    monkeypatch,
):
    # Legacy filenames don't necessarily already match the {indicator}.ptif
    # convention (pre-ARK naming used the source file's own stem) --
    # get_thumbnail_url()/build_current_file_versions() build the ARK-based
    # IIIF identifier from the indicator alone, so the copy must rename to
    # match, and the redirect marker's value must carry the indicator too.
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1",
        thumbnail_identifier="collections/collection_1/aspace_1/aspace_1_1",
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "collections/collection_1/aspace_1/aspace_1_1.ptif",
            "collections/collection_1/aspace_1/aspace_1_2.ptif",
        ],
    )
    copy_calls = []
    put_calls = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_copy_object",
        lambda bucket, source_key, dest_key: copy_calls.append((source_key, dest_key)),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_put_object",
        lambda bucket, key, **kwargs: put_calls.append((key, kwargs)),
    )

    alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    assert set(copy_calls) == {
        (
            "collections/collection_1/aspace_1/aspace_1_1.ptif",
            "ark:99999/abc123x/0001.ptif",
        ),
        (
            "collections/collection_1/aspace_1/aspace_1_2.ptif",
            "ark:99999/abc123x/0002.ptif",
        ),
    }
    put_by_key = dict(put_calls)
    assert put_by_key["collections/collection_1/aspace_1/aspace_1_1.ptif"] == {
        "website_redirect_location": "/ark:99999/abc123x/0001.ptif"
    }
    assert put_by_key["collections/collection_1/aspace_1/aspace_1_2.ptif"] == {
        "website_redirect_location": "/ark:99999/abc123x/0002.ptif"
    }


@pytest.mark.parametrize(
    "page_names",
    [
        # a cover, then pages whose indicator would also be 0001
        ["aspace_1_C", "aspace_1_p_001", "aspace_1_p_002", "aspace_1_p_004"],
        ["aspace_1_C", "aspace_1_000", "aspace_1_001", "aspace_1_002"],
    ],
)
def test_migrate_legacy_s3_object_numbers_pages_in_order_when_indicators_collide(
    monkeypatch, page_names
):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1",
        thumbnail_identifier=f"collections/collection_1/aspace_1/{page_names[0]}",
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            f"collections/collection_1/aspace_1/{name}.ptif" for name in reversed(page_names)
        ],
    )
    copy_calls = []
    put_calls = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_copy_object",
        lambda bucket, source_key, dest_key: copy_calls.append((source_key, dest_key)),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_put_object",
        lambda bucket, key, **kwargs: put_calls.append((key, kwargs)),
    )

    sequenced_filepaths = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    expected = {
        f"{number:04}": f"{name}.ptif" for number, name in enumerate(page_names, start=1)
    }
    assert {k: v.name for k, v in sequenced_filepaths.items()} == expected
    assert list(sequenced_filepaths)[0] == "0001"
    assert sorted(copy_calls) == sorted(
        (
            f"collections/collection_1/aspace_1/{filename}",
            f"ark:99999/abc123x/{indicator}.ptif",
        )
        for indicator, filename in expected.items()
    )
    put_by_key = dict(put_calls)
    for indicator, filename in expected.items():
        assert put_by_key[f"collections/collection_1/aspace_1/{filename}"] == {
            "website_redirect_location": f"/ark:99999/abc123x/{indicator}.ptif"
        }


def test_migrate_legacy_s3_object_keeps_distinct_page_indicators(monkeypatch):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1",
        thumbnail_identifier="collections/collection_1/aspace_1/aspace_1_C",
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            f"collections/collection_1/aspace_1/{name}.ptif"
            for name in ("aspace_1_C", "aspace_1_p001", "aspace_1_p002")
        ],
    )
    monkeypatch.setattr(alchemist.cascflow, "s3_copy_object", lambda *args: None)
    monkeypatch.setattr(alchemist.cascflow, "s3_put_object", lambda *args, **kwargs: None)

    sequenced_filepaths = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    assert {k: v.name for k, v in sequenced_filepaths.items()} == {
        "0001": "aspace_1_C.ptif",
        "p001": "aspace_1_p001.ptif",
        "p002": "aspace_1_p002.ptif",
    }


def test_migrate_legacy_s3_object_uses_thumbnail_url_for_component_id_named_file(
    monkeypatch,
):
    # Some collections name their legacy PTIFs after the component_id
    # itself (e.g. EX-7.ptif), with no sequence suffix at all, so
    # get_sequence_indicator() would derive a nonsense indicator ("ex-7")
    # from the filename -- the representative filename must instead be
    # read authoritatively off the image-thumbnail file_version's URL, and
    # always keyed "0001" once identified.
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_2/EX-7",
        thumbnail_identifier="collections/collection_2/EX-7/EX-7",
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: ["collections/collection_2/EX-7/EX-7.ptif"],
    )
    copy_calls = []
    put_calls = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_copy_object",
        lambda bucket, source_key, dest_key: copy_calls.append((source_key, dest_key)),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_put_object",
        lambda bucket, key, **kwargs: put_calls.append((key, kwargs)),
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/b7k3m2x", copy_ptifs=True
    )

    assert result == {"0001": Path("EX-7.ptif")}
    assert copy_calls == [
        ("collections/collection_2/EX-7/EX-7.ptif", "ark:99999/b7k3m2x/0001.ptif")
    ]
    put_by_key = dict(put_calls)
    assert put_by_key["collections/collection_2/EX-7/EX-7.ptif"] == {
        "website_redirect_location": "/ark:99999/b7k3m2x/0001.ptif"
    }


def test_migrate_legacy_s3_object_falls_back_to_0001_for_single_file_without_thumbnail(
    monkeypatch,
):
    # No image-thumbnail file_version to confirm against, but there's only
    # one legacy derivative anyway -- the same "0001" convention applies
    # regardless of what it happens to be named.
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_2/EX-7"
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: ["collections/collection_2/EX-7/EX-7.ptif"],
    )
    copy_calls = []
    put_calls = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_copy_object",
        lambda bucket, source_key, dest_key: copy_calls.append((source_key, dest_key)),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_put_object",
        lambda bucket, key, **kwargs: put_calls.append((key, kwargs)),
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/b7k3m2x", copy_ptifs=True
    )

    assert result == {"0001": Path("EX-7.ptif")}
    assert copy_calls == [
        ("collections/collection_2/EX-7/EX-7.ptif", "ark:99999/b7k3m2x/0001.ptif")
    ]
    put_by_key = dict(put_calls)
    assert put_by_key["collections/collection_2/EX-7/EX-7.ptif"] == {
        "website_redirect_location": "/ark:99999/b7k3m2x/0001.ptif"
    }


def test_get_legacy_thumbnail_identifier_returns_none_without_digital_object():
    assert alchemist.get_legacy_thumbnail_identifier({"instances": []}) is None


def test_get_legacy_thumbnail_identifier_returns_none_without_thumbnail_file_version():
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_2/EX-7"
    )
    assert alchemist.get_legacy_thumbnail_identifier(archival_object) is None


def test_get_legacy_thumbnail_identifier_returns_none_when_url_is_not_iiif_endpoint_relative(
    monkeypatch,
):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_2/EX-7",
        thumbnail_identifier="collections/collection_2/EX-7/EX-7",
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_IIIF_ENDPOINT": "https://some-other-iiif-host.example.edu",
        }.get(key, kwargs.get("default")),
    )

    assert alchemist.get_legacy_thumbnail_identifier(archival_object) is None


def test_get_legacy_thumbnail_identifier_returns_the_identifier(monkeypatch):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_2/EX-7",
        thumbnail_identifier="collections/collection_2/EX-7/EX-7",
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
        }.get(key, kwargs.get("default")),
    )

    assert (
        alchemist.get_legacy_thumbnail_identifier(archival_object)
        == "collections/collection_2/EX-7/EX-7"
    )


def test_migrate_legacy_s3_object_returns_none_when_thumbnail_filename_missing_among_multiple_ptifs(
    monkeypatch,
):
    # The image-thumbnail-derived filename doesn't match anything actually
    # on S3, and there's more than one file present -- too ambiguous to
    # guess which one is representative, so bail out rather than silently
    # picking one.
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1",
        thumbnail_identifier="collections/collection_1/aspace_1/0099",
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_IIIF_ENDPOINT": "https://iiif.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "collections/collection_1/aspace_1/0001.ptif",
            "collections/collection_1/aspace_1/0002.ptif",
        ],
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    assert result is None


def test_migrate_legacy_s3_object_skips_copy_when_copy_ptifs_false(monkeypatch):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1"
    )
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "ALCHEMIST_BUCKET": "test-bucket",
            "OUR_NMA": "resolver.example.edu",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: ["collections/collection_1/aspace_1/0001.ptif"],
    )
    copy_calls = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_copy_object",
        lambda bucket, source_key, dest_key: copy_calls.append((source_key, dest_key)),
    )
    monkeypatch.setattr(
        alchemist.cascflow, "s3_put_object", lambda bucket, key, **kwargs: None
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=False
    )

    assert result == {"0001": Path("0001.ptif")}
    assert copy_calls == []


def make_settings_validation_results(**overrides):
    base = {"results": [], "missing": [], "invalid": []}
    base.update(overrides)
    return base


def test_validate_settings_for_publication_raises_for_missing_settings():
    settings_validation_results = make_settings_validation_results(
        missing=[{"key": "ALCHEMIST_BUCKET", "kind": "string", "status": "missing", "detail": "ALCHEMIST_BUCKET is not set"}]
    )

    with pytest.raises(RuntimeError, match="SETTINGS VALIDATION FAILED"):
        alchemist.validate_settings_for_publication(settings_validation_results)


def test_validate_settings_for_publication_raises_for_invalid_settings():
    settings_validation_results = make_settings_validation_results(
        invalid=[{"key": "MAGICK_CMD", "kind": "executable", "status": "invalid", "detail": "magick not found"}]
    )

    with pytest.raises(RuntimeError, match="SETTINGS VALIDATION FAILED"):
        alchemist.validate_settings_for_publication(settings_validation_results)


def test_validate_settings_for_publication_happy_path_no_exception():
    settings_validation_results = make_settings_validation_results()

    alchemist.validate_settings_for_publication(settings_validation_results)


def test_alchemist_settings_spec_marks_our_shoulder_optional():
    spec_entry = next(
        item for item in alchemist.ALCHEMIST_SETTINGS_SPEC if item["key"] == "OUR_SHOULDER"
    )
    assert spec_entry.get("required") is False


def make_published_archival_object():
    return {
        "title": "Test Title",
        "uri": "test-uri",
        "instances": [
            {
                "digital_object": {
                    "ref": "/repositories/2/digital_objects/1",
                    "_resolved": {
                        "title": "Test Title",
                        "file_versions": [
                            {
                                "file_uri": "https://example.com/image.tif",
                                "use_statement": "Web-Access",
                                "publish": True,
                            }
                        ],
                    },
                }
            }
        ],
    }


def test_validate_metadata_for_update_raises_for_identifier_not_found():
    validation_results = {
        "identifier_level": "archival_object",
        "eligible_archival_objects": {},
        "ineligible_archival_objects": [
            {
                "component_id": "EX-1.1, EX-2",
                "detail": "❌ ARCHIVAL OBJECT NOT FOUND: EX-1.1, EX-2",
            }
        ],
    }

    with pytest.raises(RuntimeError, match="ARCHIVAL OBJECTS NOT FOUND"):
        alchemist.validate_metadata_for_update(validation_results)


def test_validate_metadata_for_update_raises_for_no_archival_objects():
    validation_results = {
        "identifier_level": "archival_object",
        "eligible_archival_objects": {},
        "ineligible_archival_objects": [],
    }

    with pytest.raises(RuntimeError, match="NO ARCHIVAL OBJECTS FOUND"):
        alchemist.validate_metadata_for_update(validation_results)


def test_validate_metadata_for_update_raises_for_unpublished_archival_object(
    monkeypatch,
):
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: (
            "https://archivesspace.example.edu"
            if key == "ARCHIVESSPACE_STAFF_URL"
            else kwargs.get("default")
        ),
    )
    validation_results = {
        "identifier_level": "archival_object",
        "eligible_archival_objects": {
            "EX-2": {"title": "Test Title", "uri": "test-uri", "instances": []}
        },
        "ineligible_archival_objects": [],
    }

    with pytest.raises(
        RuntimeError, match="ARCHIVAL OBJECTS NOT ELIGIBLE FOR METADATA UPDATE"
    ):
        alchemist.validate_metadata_for_update(validation_results)


def test_validate_metadata_for_update_happy_path_no_exception():
    validation_results = {
        "identifier_level": "archival_object",
        "eligible_archival_objects": {"EX-2": make_published_archival_object()},
        "ineligible_archival_objects": [],
    }

    alchemist.validate_metadata_for_update(validation_results)


def _video_config(key, **kwargs):
    return {
        "ALCHEMIST_BASE_URL": "https://digital.example.edu",
        "ALCHEMIST_BUCKET": "test-bucket",
        "ARCHIVESSPACE_PUBLIC_URL": "https://archivesspace.example.edu",
        "OUR_NMA": "resolver.example.edu",
    }.get(key, kwargs.get("default"))


def _published_video_archival_object(web_access_url):
    return {
        "component_id": "aspace_1",
        "title": "Test Title",
        "uri": "/repositories/2/archival_objects/1",
        "external_ark_url": "https://resolver.example.edu/ark:99999/abc123x",
        "linked_agents": [],
        "dates": [],
        "extents": [],
        "subjects": [],
        "notes": [],
        "instances": [
            {
                "digital_object": {
                    "_resolved": {
                        "file_versions": [
                            {
                                "file_uri": web_access_url,
                                "use_statement": "Web-Access",
                                "publish": True,
                            }
                        ]
                    }
                }
            }
        ],
    }


def test_get_published_media_lists_ark_prefix(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    listed_prefixes = []

    def fake_s3_list_object_keys(bucket, prefix):
        listed_prefixes.append(prefix)
        return [
            "ark:99999/abc123x/aspace_1.mp4",
            "ark:99999/abc123x/index.html",
            "ark:99999/abc123x/thumbnail.webp",
        ]

    monkeypatch.setattr(
        alchemist.cascflow, "s3_list_object_keys", fake_s3_list_object_keys
    )

    assert alchemist.get_published_media(archival_object) == (
        "video/mp4",
        ["aspace_1.mp4"],
    )
    assert listed_prefixes == ["ark:99999/abc123x/"]


def test_get_published_media_ignores_files_beside_the_sequence_named_ones(
    monkeypatch,
):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "ark:99999/abc123x/0001.mp4",
            "ark:99999/abc123x/aspace_1.mp4",
            "ark:99999/abc123x/index.html",
            "ark:99999/abc123x/thumbnail.webp",
        ],
    )

    assert alchemist.get_published_media(archival_object) == (
        "video/mp4",
        ["0001.mp4"],
    )


def test_get_published_media_names_legacy_videos_as_migrated(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    listed_prefixes = []

    def fake_s3_list_object_keys(bucket, prefix):
        listed_prefixes.append(prefix)
        return [
            "collections/collection_1/aspace_1/lecture_3.mp4",
            "collections/collection_1/aspace_1/lecture_2.mp4",
        ]

    monkeypatch.setattr(
        alchemist.cascflow, "s3_list_object_keys", fake_s3_list_object_keys
    )

    assert alchemist.get_published_media(archival_object) == (
        "video/mp4",
        ["0001.mp4", "0002.mp4"],
    )
    assert listed_prefixes == ["collections/collection_1/aspace_1/"]


def test_get_published_media_returns_none_for_images(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "ark:99999/abc123x/0001.ptif",
            "ark:99999/abc123x/manifest.json",
        ],
    )

    assert alchemist.get_published_media(archival_object) is None


def test_get_published_media_lists_sequenced_videos_in_order(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "ark:99999/abc123x/index.html",
            "ark:99999/abc123x/lecture_10.mp4",
            "ark:99999/abc123x/lecture_9.mp4",
            "ark:99999/abc123x/thumbnail.webp",
        ],
    )

    assert alchemist.get_published_media(archival_object) == (
        "video/mp4",
        ["lecture_9.mp4", "lecture_10.mp4"],
    )


@pytest.mark.parametrize(
    "filenames",
    [
        # a stale single video beside the current two parts
        ["aspace_1.mp4", "lecture_1.mp4", "lecture_2.mp4"],
        ["lecture_1.mp4", "lecture_3.mp4"],
        ["a.mp4", "b.mp4"],
        ["lecture_1r.mp4", "lecture_1v.mp4"],
    ],
)
def test_get_published_media_raises_on_videos_that_are_not_one_sequence(
    monkeypatch, filenames
):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [f"ark:99999/abc123x/{name}" for name in filenames],
    )

    with pytest.raises(ValueError, match="DISTINCT, CONTIGUOUS SEQUENCE INDICATORS"):
        alchemist.get_published_media(archival_object)


def test_get_published_media_raises_on_multiple_pdfs(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "ark:99999/abc123x/report_1.pdf",
            "ark:99999/abc123x/report_2.pdf",
        ],
    )

    with pytest.raises(ValueError, match="MULTIPLE MEDIA FILES"):
        alchemist.get_published_media(archival_object)


def test_metadata_only_video_renders_video_page_without_manifest(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    arrangement = {
        "collection_id": "collection_1",
        "collection_uri": "/repositories/2/resources/1",
    }
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "ark:99999/abc123x/aspace_1.mp4",
            "ark:99999/abc123x/index.html",
            "ark:99999/abc123x/thumbnail.webp",
        ],
    )

    def fail_s3_get_object(bucket, key):
        raise AssertionError(f"video objects have no manifest to load: {key}")

    monkeypatch.setattr(alchemist.cascflow, "s3_get_object", fail_s3_get_object)

    alchemist.archival_object_level_processing(
        build_directory, [], archival_object, arrangement, {}
    )

    object_directory = Path(build_directory.name) / "collection_1" / "aspace_1"
    page = (object_directory / "index.html").read_text()
    assert '<source src="/ark:99999/abc123x/aspace_1.mp4"' in page
    assert "UV.init" not in page
    assert not (object_directory / "manifest.json").exists()


def test_generate_archival_object_page_links_published_video_file(
    monkeypatch,
):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    arrangement = {
        "collection_id": "collection_1",
        "collection_uri": "/repositories/2/resources/1",
    }
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(alchemist, "config", _video_config)

    alchemist.generate_archival_object_page(
        build_directory,
        archival_object,
        arrangement,
        mimetype="video/mp4",
        media_filenames=["example_05_01.mp4"],
    )

    page = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "index.html"
    ).read_text()
    assert '<source src="/ark:99999/abc123x/example_05_01.mp4"' in page
    assert "<figcaption>" not in page


def test_generate_archival_object_page_stacks_sequenced_videos_in_order(
    monkeypatch,
):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    arrangement = {
        "collection_id": "collection_1",
        "collection_uri": "/repositories/2/resources/1",
    }
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(alchemist, "config", _video_config)

    alchemist.generate_archival_object_page(
        build_directory,
        archival_object,
        arrangement,
        mimetype="video/mp4",
        media_filenames=["lecture_1.mp4", "lecture_2.mp4"],
    )

    page = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "index.html"
    ).read_text()
    part_1 = page.index("<figcaption>Part 1 of 2</figcaption>")
    source_1 = page.index('<source src="/ark:99999/abc123x/lecture_1.mp4"')
    part_2 = page.index("<figcaption>Part 2 of 2</figcaption>")
    source_2 = page.index('<source src="/ark:99999/abc123x/lecture_2.mp4"')
    assert part_1 < source_1 < part_2 < source_2
    assert page.count('preload="metadata"') == 2


@pytest.mark.parametrize(
    "filenames, mimetype, media_filenames",
    [
        (["lecture_2.mp4", "lecture_1.mp4"], "video/mp4", ["0001.mp4", "0002.mp4"]),
        (["aspace_1.mp4"], "video/mp4", ["0001.mp4"]),
        (["Report.PDF"], "application/pdf", ["0001.pdf"]),
        (["page_1.jpg", "page_2.jpg"], "", []),
    ],
)
def test_archival_object_level_processing_chooses_the_page_type(
    monkeypatch, filenames, mimetype, media_filenames
):
    filepaths = [Path(filename) for filename in filenames]
    # as execute() sequences them: a single file is always 0001
    sequenced_filepaths = {
        alchemist.get_sequence_indicator(path): path
        for path in sorted(filepaths, key=alchemist.get_sequence_indicator)
    }
    if len(filepaths) == 1:
        sequenced_filepaths = {"0001": filepaths[0]}
    pages = []
    monkeypatch.setattr(
        alchemist,
        "generate_archival_object_page",
        lambda *args: pages.append(args[3:]),
    )
    monkeypatch.setattr(alchemist, "generate_iiif_manifest", lambda *args: None)
    monkeypatch.setattr(
        alchemist, "loop_over_archival_object_files", lambda *args: None
    )

    alchemist.archival_object_level_processing(
        None, filepaths, {"component_id": "aspace_1"}, {}, sequenced_filepaths
    )

    assert pages == [(mimetype, media_filenames)]


def _render_video_page(monkeypatch, config):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    arrangement = {
        "collection_id": "collection_1",
        "collection_uri": "/repositories/2/resources/1",
    }
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(alchemist, "config", config)
    alchemist.generate_archival_object_page(
        build_directory,
        archival_object,
        arrangement,
        mimetype="video/mp4",
        media_filenames=["aspace_1.mp4"],
    )
    return (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "index.html"
    ).read_text()


def test_generated_page_escapes_the_title(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    archival_object["title"] = 'A "quoted" <emph render="italic">Title</emph> & more'
    arrangement = {
        "collection_id": "collection_1",
        "collection_title": "Collection 1",
        "collection_uri": "/repositories/2/resources/1",
    }
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(alchemist, "config", _video_config)
    alchemist.generate_archival_object_page(
        build_directory,
        archival_object,
        arrangement,
        mimetype="video/mp4",
        media_filenames=["aspace_1.mp4"],
    )
    page = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "index.html"
    ).read_text()
    escaped = (
        "A &#34;quoted&#34; &lt;emph render=&#34;italic&#34;&gt;Title&lt;/emph&gt;"
        " &amp; more"
    )
    assert f"<title>{escaped}</title>" in page
    assert f'title="open the {escaped} collection guide metadata record"' in page
    assert "<emph" not in page


def test_generated_page_omits_matomo_tracker_by_default(monkeypatch):
    page = _render_video_page(monkeypatch, _video_config)
    assert "matomo" not in page


def test_generated_page_includes_configured_matomo_tracker(monkeypatch):
    def config(key, **kwargs):
        return {
            "MATOMO_URL": "https://analytics.example.org/",
            "MATOMO_SITE_ID": "7",
        }.get(key) or _video_config(key, **kwargs)

    page = _render_video_page(monkeypatch, config)
    assert (
        'src="https://analytics.example.org/matomo.php?idsite=7&amp;rec=1"' in page
    )


def test_generated_page_loads_the_usage_beacon_with_its_ark(monkeypatch):
    page = _render_video_page(monkeypatch, _video_config)
    assert '<img src="/caltecharchives.gif?id=ark%3A99999/abc123x" width="1"' in page


def test_generated_page_has_the_global_lite_footer(monkeypatch):
    page = _render_video_page(monkeypatch, _video_config)
    assert 'src="https://media.library.caltech.edu/cl-webcomponents/footer-global-lite.js"' in page
    assert "<footer-global-lite" in page
    assert 'viewBox="0 0 1200 148"' in page

def test_matomo_tracker_needs_both_settings(monkeypatch):
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: (
            "https://analytics.example.org/"
            if key == "MATOMO_URL"
            else kwargs.get("default")
        ),
    )
    assert alchemist.get_matomo_tracker_url() == ""


def test_migrate_legacy_s3_object_renames_mp4_with_headers_and_copies_thumbnail(
    monkeypatch,
):
    archival_object = _migration_archival_object(
        "https://digital.example.edu/collections/collection_1/aspace_1"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "collections/collection_1/aspace_1/Lecture 7.mp4",
            "collections/collection_1/aspace_1/index.html",
            "collections/collection_1/aspace_1/thumbnail.webp",
        ],
    )
    media_copies = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "establish_s3_connection",
        lambda: SimpleNamespace(
            copy=lambda *args, **kwargs: media_copies.append((args, kwargs))
        ),
    )
    copy_calls = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_copy_object",
        lambda bucket, source_key, dest_key: copy_calls.append((source_key, dest_key)),
    )
    monkeypatch.setattr(
        alchemist.cascflow, "s3_put_object", lambda bucket, key, **kwargs: None
    )

    result = alchemist.migrate_legacy_s3_object(
        archival_object, "ark:99999/abc123x", copy_ptifs=True
    )

    assert result == {"0001": Path("Lecture 7.mp4")}
    assert media_copies == [
        (
            (
                {
                    "Bucket": "test-bucket",
                    "Key": "collections/collection_1/aspace_1/Lecture 7.mp4",
                },
                "test-bucket",
                "ark:99999/abc123x/0001.mp4",
            ),
            {
                "ExtraArgs": {
                    "ContentType": "video/mp4",
                    "ContentDisposition": (
                        'inline; filename="ark_99999_abc123x_0001.mp4"'
                    ),
                    "MetadataDirective": "REPLACE",
                }
            },
        )
    ]
    assert set(copy_calls) == {
        (
            "collections/collection_1/aspace_1/thumbnail.webp",
            "ark:99999/abc123x/thumbnail.webp",
        ),
    }


@pytest.mark.parametrize(
    ("filenames", "expected"),
    [
        (["aspace_1.mp4"], {"0001": "aspace_1.mp4"}),
        (["HaleGE_01_02_003.mp4"], {"0001": "HaleGE_01_02_003.mp4"}),
        (
            ["tape_3.mp4", "tape_2.mp4"],
            {"0001": "tape_2.mp4", "0002": "tape_3.mp4"},
        ),
    ],
)
def test_number_legacy_media(filenames, expected):
    assert alchemist.number_legacy_media(filenames) == expected


@pytest.mark.parametrize("mimetype", ["", "video/mp4"])
def test_generate_archival_object_page_loads_self_hosted_assets(monkeypatch, mimetype):
    arrangement = {
        "collection_id": "collection_1",
        "collection_uri": "/repositories/2/resources/1",
    }
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test Title",
        "uri": "/repositories/2/archival_objects/1",
        "external_ark_url": "https://resolver.example.edu/ark:99999/abc123x",
        "linked_agents": [],
        "dates": [],
        "extents": [],
        "subjects": [],
        "notes": [],
    }
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "ALCHEMIST_BASE_URL": "https://digital.example.edu/",
            "OUR_NMA": "resolver.example.edu",
            "ARCHIVESSPACE_PUBLIC_URL": "https://archivesspace.example.edu",
        }.get(key, kwargs.get("default")),
    )

    alchemist.generate_archival_object_page(
        build_directory, archival_object, arrangement, mimetype=mimetype
    )

    page = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "index.html"
    ).read_text()
    assert (
        '<link rel="stylesheet" href="/alchemist/assets/pico/2.1.1/css/pico.min.css">'
        in page
    )
    if not mimetype:
        assert (
            '<script src="/alchemist/assets/universalviewer/4.4.4/dist/umd/UV.js"></script>'
            in page
        )
        assert (
            '<link rel="stylesheet" href="/alchemist/assets/universalviewer/4.4.4/dist/uv.css">'
            in page
        )
    assert "cdn.jsdelivr.net" not in page


def _frontend_markers(packages):
    return {
        alchemist.get_frontend_assets_marker_key(name): json.dumps(
            {"integrity": alchemist.FRONTEND_PACKAGES[name]["integrity"]}
        )
        for name in packages
    }


def _patch_marker_store(monkeypatch, markers):
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {"ALCHEMIST_BUCKET": "test-bucket"}.get(
            key, kwargs.get("default")
        ),
    )

    def fake_s3_get_object(bucket, key):
        if key not in markers:
            return None
        return {"Body": SimpleNamespace(read=lambda: markers[key].encode())}

    monkeypatch.setattr(alchemist.cascflow, "s3_get_object", fake_s3_get_object)


def test_validate_frontend_assets_for_publication_passes_when_all_published(
    monkeypatch,
):
    _patch_marker_store(
        monkeypatch, _frontend_markers(alchemist.FRONTEND_PACKAGES.keys())
    )

    alchemist.validate_frontend_assets_for_publication()


def test_validate_frontend_assets_for_publication_raises_when_marker_missing(
    monkeypatch,
):
    _patch_marker_store(monkeypatch, _frontend_markers(["pico"]))

    with pytest.raises(RuntimeError, match="FRONT-END ASSETS VALIDATION FAILED"):
        alchemist.validate_frontend_assets_for_publication()


def test_validate_frontend_assets_for_publication_raises_on_integrity_mismatch(
    monkeypatch,
):
    markers = _frontend_markers(alchemist.FRONTEND_PACKAGES.keys())
    markers[alchemist.get_frontend_assets_marker_key("universalviewer")] = json.dumps(
        {"integrity": "sha512-somethingelse"}
    )
    _patch_marker_store(monkeypatch, markers)

    with pytest.raises(RuntimeError, match="FRONT-END ASSETS VALIDATION FAILED"):
        alchemist.validate_frontend_assets_for_publication()


def test_get_frontend_assets_marker_key():
    assert (
        alchemist.get_frontend_assets_marker_key("universalviewer")
        == "alchemist/assets/universalviewer/4.4.4/.published.json"
    )


@pytest.mark.parametrize(
    "base_url, expected",
    [
        (
            "https://digital.example.edu/",
            "/alchemist/assets/universalviewer/4.4.4/dist/umd/UV.js",
        ),
        (
            "https://digital.example.edu",
            "/alchemist/assets/universalviewer/4.4.4/dist/umd/UV.js",
        ),
        (
            "https://example.edu/digital/",
            "/digital/alchemist/assets/universalviewer/4.4.4/dist/umd/UV.js",
        ),
    ],
)
def test_get_frontend_asset_path_is_root_relative(monkeypatch, base_url, expected):
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {"ALCHEMIST_BASE_URL": base_url}.get(
            key, kwargs.get("default")
        ),
    )

    assert (
        alchemist.get_frontend_asset_path("universalviewer", "dist/umd/UV.js")
        == expected
    )


MINIMAL_PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 300]>>endobj\n"
    b"trailer<</Root 1 0 R>>\n%%EOF\n"
)


def test_is_publication_file_supported_accepts_pdfs():
    assert alchemist.is_publication_file_supported(Path("report.pdf")) is True
    assert alchemist.is_publication_file_supported(Path("REPORT.PDF")) is True


def test_get_published_media_finds_a_pdf(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "ark:99999/abc123x/Report.PDF",
            "ark:99999/abc123x/index.html",
            "ark:99999/abc123x/thumbnail.webp",
        ],
    )

    assert alchemist.get_published_media(archival_object) == (
        "application/pdf",
        ["Report.PDF"],
    )


def test_get_published_media_raises_on_a_video_and_a_pdf(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "ark:99999/abc123x/a.mp4",
            "ark:99999/abc123x/b.pdf",
        ],
    )

    with pytest.raises(ValueError, match="MULTIPLE MEDIA FILES"):
        alchemist.get_published_media(archival_object)


def test_generate_archival_object_page_embeds_the_pdfjs_viewer(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    archival_object["title"] = 'Report "Final"'
    arrangement = {
        "collection_id": "collection_1",
        "collection_uri": "/repositories/2/resources/1",
    }
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(alchemist, "config", _video_config)

    alchemist.generate_archival_object_page(
        build_directory,
        archival_object,
        arrangement,
        mimetype="application/pdf",
        media_filenames=["report.pdf"],
    )

    page = (
        Path(build_directory.name) / "collection_1" / "aspace_1" / "index.html"
    ).read_text()
    assert (
        '<iframe src="/alchemist/assets/pdfjs/6.4.299/web/viewer.html'
        '?file=%2Fark%3A99999%2Fabc123x%2Freport.pdf"'
    ) in page
    assert 'title="Report &#34;Final&#34;"' in page
    assert 'options.set("enableScripting", false);' in page
    assert "<video" not in page
    assert "UV.init" not in page


def test_metadata_only_pdf_renders_pdf_page_without_manifest(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    arrangement = {
        "collection_id": "collection_1",
        "collection_uri": "/repositories/2/resources/1",
    }
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(alchemist, "config", _video_config)
    monkeypatch.setattr(
        alchemist.cascflow,
        "s3_list_object_keys",
        lambda bucket, prefix: [
            "ark:99999/abc123x/report.pdf",
            "ark:99999/abc123x/index.html",
            "ark:99999/abc123x/thumbnail.webp",
        ],
    )

    def fail_s3_get_object(bucket, key):
        raise AssertionError(f"PDF objects have no manifest to load: {key}")

    monkeypatch.setattr(alchemist.cascflow, "s3_get_object", fail_s3_get_object)

    alchemist.archival_object_level_processing(
        build_directory, [], archival_object, arrangement, {}
    )

    object_directory = Path(build_directory.name) / "collection_1" / "aspace_1"
    page = (object_directory / "index.html").read_text()
    assert "web/viewer.html?file=%2Fark%3A99999%2Fabc123x%2Freport.pdf" in page
    assert not (object_directory / "manifest.json").exists()


def test_get_thumbnail_url_for_a_pdf_is_its_rendered_thumbnail(monkeypatch):
    archival_object = _published_video_archival_object(
        "https://digital.example.edu/ark:99999/abc123x"
    )
    monkeypatch.setattr(alchemist, "config", _video_config)

    assert (
        alchemist.get_thumbnail_url(
            [], archival_object, {}, {"0001": Path("report.pdf")}
        )
        == "https://digital.example.edu/ark:99999/abc123x/thumbnail.webp"
    )


def test_copy_pdf_with_thumbnail_names_it_by_sequence(monkeypatch, tmp_path):
    source = tmp_path / "Report.PDF"
    source.write_bytes(MINIMAL_PDF)
    build_directory = tempfile.TemporaryDirectory()
    rendered = []
    monkeypatch.setattr(
        alchemist,
        "render_pdf_thumbnail",
        lambda pdf_path, thumbnail_path: rendered.append((pdf_path, thumbnail_path)),
    )

    alchemist.copy_pdf_with_thumbnail(
        build_directory,
        source,
        {"component_id": "aspace_1"},
        {"collection_id": "collection_1"},
        "0001",
    )

    published = Path(build_directory.name) / "collection_1" / "aspace_1"
    assert (published / "0001.pdf").read_bytes() == MINIMAL_PDF
    assert rendered == [(published / "0001.pdf", published / "thumbnail.webp")]


@pytest.mark.skipif(shutil.which("vips") is None, reason="vips not installed")
def test_render_pdf_thumbnail_is_200_pixels_wide(monkeypatch, tmp_path):
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {"VIPS_CMD": shutil.which("vips")}.get(
            key, kwargs.get("default")
        ),
    )
    pdf = tmp_path / "tall.pdf"
    pdf.write_bytes(MINIMAL_PDF)

    try:
        alchemist.render_pdf_thumbnail(pdf, tmp_path / "thumbnail.webp")
    except subprocess.CalledProcessError as e:
        if "pdfload" in e.stderr or "is not a known file format" in e.stderr:
            pytest.skip("vips was built without PDF support")
        raise

    header = subprocess.run(
        [shutil.which("vipsheader") or "vipsheader", str(tmp_path / "thumbnail.webp")],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    # the 200x300 page keeps its aspect ratio at width 200
    assert "200x300" in header


def _validate_source(monkeypatch, tmp_path, entries, render=None):
    source = tmp_path / "source"
    source.mkdir()
    for relative, content in entries.items():
        path = source / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    monkeypatch.setattr(
        alchemist, "is_archival_object_eligible_for_publication", lambda ao, p: True
    )
    if render:
        monkeypatch.setattr(alchemist, "render_pdf_thumbnail", render)
    return {
        "source_path": str(source),
        "eligible_archival_objects": {
            Path(relative).parts[0].rsplit(".", 1)[0]: {} for relative in entries
        },
        "file_count": len(entries),
    }


def test_validate_digital_files_accepts_a_single_renderable_pdf(monkeypatch, tmp_path):
    validation_results = _validate_source(
        monkeypatch,
        tmp_path,
        {"report.pdf": MINIMAL_PDF},
        render=lambda pdf_path, thumbnail_path: None,
    )

    alchemist.validate_digital_files_for_publication(validation_results, "files")


def test_validate_digital_files_rejects_a_pdf_in_a_directory(monkeypatch, tmp_path):
    validation_results = _validate_source(
        monkeypatch,
        tmp_path,
        {"report/report_0001.pdf": MINIMAL_PDF},
    )

    with pytest.raises(RuntimeError, match="SINGLE FILE, NOT IN A DIRECTORY"):
        alchemist.validate_digital_files_for_publication(validation_results, "files")


def test_validate_digital_files_accepts_a_directory_of_sequenced_videos(
    monkeypatch, tmp_path
):
    validation_results = _validate_source(
        monkeypatch,
        tmp_path,
        {"lecture/lecture_1.mp4": b"tape 1", "lecture/lecture_2.mp4": b"tape 2"},
    )

    alchemist.validate_digital_files_for_publication(validation_results, "files")


def test_validate_digital_files_rejects_videos_mixed_with_images(monkeypatch, tmp_path):
    validation_results = _validate_source(
        monkeypatch,
        tmp_path,
        {"lecture/lecture_1.mp4": b"tape 1", "lecture/lecture_2.jpg": b"image"},
    )

    with pytest.raises(RuntimeError, match="ONLY IMAGES OR ONLY MP4 VIDEOS"):
        alchemist.validate_digital_files_for_publication(validation_results, "files")


def test_validate_digital_files_rejects_a_pdf_vips_cannot_render(monkeypatch, tmp_path):
    def fail_render(pdf_path, thumbnail_path):
        raise subprocess.CalledProcessError(1, ["vips"], stderr="not a known format")

    validation_results = _validate_source(
        monkeypatch, tmp_path, {"report.pdf": b"not a pdf"}, render=fail_render
    )

    with pytest.raises(RuntimeError, match="CAN'T RENDER A THUMBNAIL"):
        alchemist.validate_digital_files_for_publication(validation_results, "files")


def test_video_derivative_failure_propagates(monkeypatch, tmp_path):
    source = tmp_path / "aspace_1.mp4"
    source.write_bytes(b"not really a video")
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "FFPROBE_CMD": "ffprobe",
            "FFMPEG_CMD": "ffmpeg",
        }.get(key, kwargs.get("default")),
    )

    def fail_run(command, **kwargs):
        raise subprocess.CalledProcessError(1, command, stderr="Invalid data")

    monkeypatch.setattr(alchemist.subprocess, "run", fail_run)

    # raising, rather than logging and carrying on, is what lets
    # loop_over_archival_object_files() stop the object being published
    with pytest.raises(subprocess.CalledProcessError):
        alchemist.conditional_derivative_file_processing(
            tempfile.TemporaryDirectory(),
            source,
            {"component_id": "aspace_1"},
            {"collection_id": "collection_1"},
            "0001",
            True,
        )


def test_copy_video_with_thumbnail_uses_the_midpoint_frame(monkeypatch, tmp_path):
    source = tmp_path / "aspace_1.mp4"
    source.write_bytes(b"video bytes")
    build_directory = tempfile.TemporaryDirectory()
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "FFPROBE_CMD": "ffprobe",
            "FFMPEG_CMD": "ffmpeg",
        }.get(key, kwargs.get("default")),
    )
    commands = []

    def fake_run(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(stdout="10.0\n")

    monkeypatch.setattr(alchemist.subprocess, "run", fake_run)

    alchemist.copy_video_with_thumbnail(
        build_directory,
        source,
        {"component_id": "aspace_1"},
        {"collection_id": "collection_1"},
        "0001",
        write_thumbnail=True,
    )

    published = Path(build_directory.name) / "collection_1" / "aspace_1"
    assert (published / "0001.mp4").read_bytes() == b"video bytes"
    assert commands[0][0] == "ffprobe"
    ffmpeg = commands[1]
    assert ffmpeg[0] == "ffmpeg"
    assert ffmpeg[ffmpeg.index("-ss") + 1] == "5.0"
    assert ffmpeg[-1] == (published / "thumbnail.webp").as_posix()


def test_copy_video_with_thumbnail_skips_the_thumbnail_for_a_later_tape(
    monkeypatch, tmp_path
):
    source = tmp_path / "lecture_2.mp4"
    source.write_bytes(b"tape 2")
    build_directory = tempfile.TemporaryDirectory()

    def fail_run(command, **kwargs):
        raise AssertionError(f"unexpected command: {command}")

    monkeypatch.setattr(alchemist.subprocess, "run", fail_run)

    alchemist.copy_video_with_thumbnail(
        build_directory,
        source,
        {"component_id": "lecture"},
        {"collection_id": "collection_1"},
        "0002",
        write_thumbnail=False,
    )

    published = Path(build_directory.name) / "collection_1" / "lecture"
    assert (published / "0002.mp4").read_bytes() == b"tape 2"
    assert not (published / "thumbnail.webp").exists()


def test_loop_over_archival_object_files_marks_only_the_first_file(monkeypatch):
    calls = []

    class InlineExecutor:
        def __init__(self, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def submit(self, function, *args):
            calls.append(args)
            future = concurrent.futures.Future()
            future.set_result(None)
            return future

    monkeypatch.setattr(alchemist, "ProcessPoolExecutor", InlineExecutor)
    sequenced_filepaths = {
        "0001": Path("lecture_1.mp4"),
        "0002": Path("lecture_2.mp4"),
    }

    alchemist.loop_over_archival_object_files(
        None, list(sequenced_filepaths.values()), {}, {}, sequenced_filepaths
    )

    assert [(args[1].name, args[-1]) for args in calls] == [
        ("lecture_1.mp4", True),
        ("lecture_2.mp4", False),
    ]


class FakeListingS3Client:
    """Lists the given {key: size} objects one per page, so the listing must
    follow continuation tokens, and records the keys it is asked to delete."""

    def __init__(self, objects, failing_keys=()):
        self.objects = list(objects.items())
        self.failing_keys = set(failing_keys)
        self.deleted_keys = []

    def list_objects_v2(self, Bucket, Prefix, ContinuationToken=None):
        assert Bucket == "bucket-name"
        listed = [item for item in self.objects if item[0].startswith(Prefix)]
        index = int(ContinuationToken or 0)
        response = {
            "Contents": [
                {"Key": key, "Size": size} for key, size in listed[index : index + 1]
            ]
        }
        if index + 1 < len(listed):
            response.update(IsTruncated=True, NextContinuationToken=str(index + 1))
        return response

    def delete_objects(self, Bucket, Delete):
        keys = [entry["Key"] for entry in Delete["Objects"]]
        self.deleted_keys += [key for key in keys if key not in self.failing_keys]
        return {
            "Errors": [
                {"Key": key, "Code": "AccessDenied"}
                for key in keys
                if key in self.failing_keys
            ]
        }


def test_remove_leftover_access_files_removes_what_was_not_published():
    s3_client = FakeListingS3Client(
        {
            "ark:99999/abc123x/0001.ptif": 10,
            "ark:99999/abc123x/0002.ptif": 10,
            "ark:99999/abc123x/0003.ptif": 10,
            "ark:99999/abc123x/0003.ptif.metadata.json": 10,
            "ark:99999/abc123x/0002.mp4": 10,
            "ark:99999/abc123x/Lecture.MP4": 10,
            "ark:99999/abc123x/0001.pdf": 10,
            "ark:99999/abc123x/Old name.mp4": 0,
            "ark:99999/abc123x/thumbnail.webp": 10,
            "ark:99999/abc123x/index.html": 10,
            "ark:99999/abc123x/manifest.json": 10,
            "ark:99999/abc123xy/0009.ptif": 10,
        }
    )

    alchemist.remove_leftover_access_files(
        s3_client,
        "bucket-name",
        "ark:99999/abc123x",
        {"0001.ptif", "0002.ptif", "0002.ptif.metadata.json", "index.html"},
    )

    assert s3_client.deleted_keys == [
        "ark:99999/abc123x/0003.ptif",
        "ark:99999/abc123x/0003.ptif.metadata.json",
        "ark:99999/abc123x/0002.mp4",
        "ark:99999/abc123x/Lecture.MP4",
        "ark:99999/abc123x/0001.pdf",
    ]


def test_remove_leftover_access_files_logs_a_failed_deletion(caplog):
    s3_client = FakeListingS3Client(
        {"ark:99999/abc123x/0002.mp4": 10, "ark:99999/abc123x/0003.mp4": 10},
        failing_keys={"ark:99999/abc123x/0002.mp4"},
    )

    with caplog.at_level(logging.INFO, logger="alchemist"):
        alchemist.remove_leftover_access_files(
            s3_client, "bucket-name", "ark:99999/abc123x", {"0001.mp4"}
        )

    assert s3_client.deleted_keys == ["ark:99999/abc123x/0003.mp4"]
    assert "LEFTOVER FILE NOT REMOVED: ark:99999/abc123x/0002.mp4" in caplog.text
    assert "LEFTOVER FILE REMOVED: ark:99999/abc123x/0003.mp4" in caplog.text
    assert "LEFTOVER FILE REMOVED: ark:99999/abc123x/0002.mp4" not in caplog.text


@pytest.mark.parametrize(
    ("remove_leftovers", "expected_deleted_keys"),
    [(False, []), (True, ["ark:99999/abc123x/0001.ptif"])],
)
def test_publish_archival_object_access_files_removes_leftovers_only_when_asked(
    monkeypatch, remove_leftovers, expected_deleted_keys
):
    # a metadata run builds only the page and manifest, so its publish must
    # leave the page images it didn't build in place
    build_directory = tempfile.TemporaryDirectory()
    access_path = Path(build_directory.name, "collection_1", "aspace_1")
    access_path.mkdir(parents=True)
    for name in ["index.html", "manifest.json"]:
        (access_path / name).write_bytes(b"")
    monkeypatch.setattr(
        alchemist,
        "config",
        lambda key, **kwargs: {
            "OUR_NMA": "digital.example.edu",
            "S5CMD_CMD": "s5cmd",
            "ALCHEMIST_BUCKET": "bucket-name",
            "AWS_ACCESS_KEY_ID": "access",
            "AWS_SECRET_ACCESS_KEY": "secret",
        }.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(
        alchemist.subprocess, "run", lambda cmd, **kwargs: SimpleNamespace(stdout="")
    )
    s3_client = FakeListingS3Client({"ark:99999/abc123x/0001.ptif": 10})
    monkeypatch.setattr(alchemist.boto3, "client", lambda *args, **kwargs: s3_client)

    alchemist.publish_archival_object_access_files(
        build_directory,
        {
            "component_id": "aspace_1",
            "external_ark_url": "https://digital.example.edu/ark:99999/abc123x",
        },
        {"collection_id": "collection_1"},
        remove_leftovers=remove_leftovers,
    )

    assert s3_client.deleted_keys == expected_deleted_keys
