import argparse

from pathlib import Path


import pytest

import alchemist


FAKE_CONFIG = {
    "OUR_NMA": "resolver.example.edu",
    "OUR_NAAN": "99999",
    "RESOLVER_BUCKET": "resolver-bucket",
    "ALCHEMIST_BASE_URL": "https://digital.example.edu",
    "AWS_ACCESS_KEY_ID": "dummy",
    "AWS_SECRET_ACCESS_KEY": "dummy",
}


def patch_config_and_args(monkeypatch, tmp_path, target, context):
    """Point alchemist and cascflow at FAKE_CONFIG and make main() see the
    given command-line target and context."""
    settings_file = tmp_path / "settings.ini"
    settings_file.write_text("[settings]\nDUMMY=1\n")
    monkeypatch.setattr(
        alchemist.cascflow.cascflow,
        "_config",
        lambda key, **kwargs: FAKE_CONFIG.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(alchemist.cascflow, "set_config", lambda cfg: None)
    monkeypatch.setattr(alchemist.cascflow, "setup_logging", lambda _: None)
    monkeypatch.setattr(
        alchemist.parser,
        "parse_args",
        lambda: argparse.Namespace(
            command="execute",
            target=target,
            context=context,
            settings=settings_file.as_posix(),
        ),
    )


def fail_after_minting(*args):
    raise RuntimeError("simulated failure after minting")


def test_execute_publication_mints_and_persists_external_ark_url(
    monkeypatch, tmp_path, patch_fake_archivesspace
):
    settings_file = tmp_path / "settings.ini"
    settings_file.write_text("[settings]\nDUMMY=1\n")

    archival_object = {
        "component_id": "aspace_1",
        "title": "Test AO",
        "uri": "/repositories/2/archival_objects/1",
        "linked_agents": [{"title": "Test Creator"}],
        "dates": [{"label": "2024"}],
    }
    arrangement = {"collection_id": "collection_1"}

    patch_fake_archivesspace["archival_objects_by_uri"][archival_object["uri"]] = {
        "uri": archival_object["uri"],
        "component_id": archival_object["component_id"],
        "external_ark_url": "",
    }

    def fake_config(key, **kwargs):
        config_map = {
            "OUR_NMA": "resolver.example.edu",
            "OUR_NAAN": "99999",
            "RESOLVER_BUCKET": "resolver-bucket",
            "ALCHEMIST_BASE_URL": "https://digital.example.edu",
            "AWS_ACCESS_KEY_ID": "dummy",
            "AWS_SECRET_ACCESS_KEY": "dummy",
        }
        return config_map.get(key, kwargs.get("default"))

    # Patch the shared _config singleton directly so cascflow-internal calls,
    # like establish_s3_connection(), see fake_config too -- not just
    # alchemist's own config() calls. Also stub set_config to a no-op so
    # main()'s own real set_config(Config(RepositoryIni(...))) call (reading
    # the near-empty settings_file above) doesn't clobber _config afterward.
    monkeypatch.setattr(alchemist.cascflow.cascflow, "_config", fake_config)
    monkeypatch.setattr(alchemist.cascflow, "set_config", lambda cfg: None)
    monkeypatch.setattr(alchemist.cascflow, "setup_logging", lambda _: None)

    monkeypatch.setattr(
        alchemist.parser,
        "parse_args",
        lambda: argparse.Namespace(
            command="execute",
            target="publication",
            context="VOL-001",
            settings=settings_file.as_posix(),
        ),
    )

    monkeypatch.setattr(
        alchemist.cascflow,
        "execute",
        lambda context, batch_set_id, target: iter(
            [
                (
                    tmp_path / "batch",
                    tmp_path / "stage_2" / "aspace_1",
                    [Path("dummy_001.tif")],
                    archival_object,
                    arrangement,
                )
            ]
        ),
    )
    monkeypatch.setattr(
        alchemist.arkminter, "mint_ark", lambda **kwargs: "ark:99999/abc123x"
    )
    monkeypatch.setattr(
        alchemist, "archival_object_level_processing", lambda *args: None
    )
    monkeypatch.setattr(
        alchemist, "publish_archival_object_access_files", lambda *args: None
    )
    monkeypatch.setattr(
        alchemist, "create_digital_object_file_versions", lambda *args: None
    )
    monkeypatch.setattr(alchemist.cascflow, "move_to_stage_3", lambda *args: None)

    alchemist.main()

    updated = patch_fake_archivesspace["archival_objects_by_uri"][
        archival_object["uri"]
    ]
    assert (
        updated["external_ark_url"] == "https://resolver.example.edu/ark:99999/abc123x"
    )
    assert patch_fake_archivesspace["posts"]


def test_execute_metadata_saves_minted_ark_before_a_later_failure(
    monkeypatch, tmp_path, patch_fake_archivesspace
):
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test AO",
        "uri": "/repositories/2/archival_objects/1",
        "linked_agents": [],
        "dates": [],
    }
    patch_fake_archivesspace["archival_objects_by_uri"][archival_object["uri"]] = {
        "uri": archival_object["uri"],
        "external_ark_url": "",
    }
    patch_config_and_args(monkeypatch, tmp_path, "metadata", "aspace_1")
    monkeypatch.setattr(
        alchemist.cascflow,
        "validate_metadata_identifier",
        lambda context: {
            "identifier_level": "archival_object",
            "eligible_archival_objects": {"aspace_1": archival_object},
        },
    )
    monkeypatch.setattr(
        alchemist, "is_archival_object_eligible_for_metadata_update", lambda ao: True
    )
    monkeypatch.setattr(
        alchemist.arkminter, "mint_ark", lambda **kwargs: "ark:99999/abc123x"
    )
    monkeypatch.setattr(
        alchemist.cascflow, "get_arrangement", lambda ao: {"collection_id": "c1"}
    )
    monkeypatch.setattr(
        alchemist, "archival_object_level_processing", fail_after_minting
    )

    with pytest.raises(RuntimeError, match="simulated failure"):
        alchemist.main()

    saved = patch_fake_archivesspace["archival_objects_by_uri"][archival_object["uri"]]
    assert saved["external_ark_url"] == "https://resolver.example.edu/ark:99999/abc123x"


def test_execute_publication_saves_minted_ark_before_a_later_failure(
    monkeypatch, tmp_path, patch_fake_archivesspace
):
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test AO",
        "uri": "/repositories/2/archival_objects/1",
        "linked_agents": [],
        "dates": [],
    }
    patch_fake_archivesspace["archival_objects_by_uri"][archival_object["uri"]] = {
        "uri": archival_object["uri"],
        "external_ark_url": "",
    }
    patch_config_and_args(monkeypatch, tmp_path, "publication", "VOL-001")
    monkeypatch.setattr(
        alchemist.cascflow,
        "execute",
        lambda context, batch_set_id, target: iter(
            [
                (
                    tmp_path / "batch",
                    tmp_path / "stage_2" / "aspace_1",
                    [Path("dummy_001.tif")],
                    archival_object,
                    {"collection_id": "c1"},
                )
            ]
        ),
    )
    monkeypatch.setattr(
        alchemist.arkminter, "mint_ark", lambda **kwargs: "ark:99999/abc123x"
    )
    monkeypatch.setattr(
        alchemist, "archival_object_level_processing", fail_after_minting
    )

    with pytest.raises(RuntimeError, match="simulated failure"):
        alchemist.main()

    saved = patch_fake_archivesspace["archival_objects_by_uri"][archival_object["uri"]]
    assert saved["external_ark_url"] == "https://resolver.example.edu/ark:99999/abc123x"


@pytest.mark.parametrize("use_statement", ["Persistent-URL", "Web-Access"])
def test_get_our_ark_refuses_to_mint_over_ark_based_file_versions(
    monkeypatch, tmp_path, patch_fake_archivesspace, use_statement
):
    patch_config_and_args(monkeypatch, tmp_path, "metadata", "aspace_1")
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test AO",
        "uri": "/repositories/2/archival_objects/1",
        "linked_agents": [],
        "dates": [],
        "instances": [
            {
                "digital_object": {
                    "_resolved": {
                        "file_versions": [
                            {
                                "use_statement": use_statement,
                                "file_uri": "https://digital.example.edu/ark:99999/m5mpgz",
                            }
                        ]
                    }
                }
            }
        ],
    }
    mint_calls = []
    monkeypatch.setattr(
        alchemist.arkminter, "mint_ark", lambda **kwargs: mint_calls.append(kwargs)
    )

    with pytest.raises(RuntimeError, match="NOT MINTING"):
        alchemist.get_our_ark(archival_object)

    assert mint_calls == []
    assert patch_fake_archivesspace["posts"] == []


def test_get_our_ark_mints_over_legacy_web_access_file_version(
    monkeypatch, tmp_path, patch_fake_archivesspace
):
    patch_config_and_args(monkeypatch, tmp_path, "metadata", "aspace_1")
    archival_object = {
        "component_id": "aspace_1",
        "title": "Test AO",
        "uri": "/repositories/2/archival_objects/1",
        "linked_agents": [],
        "dates": [],
        "instances": [
            {
                "digital_object": {
                    "_resolved": {
                        "file_versions": [
                            {
                                "use_statement": "Web-Access",
                                "file_uri": "https://digital.example.edu/c1/aspace_1",
                            }
                        ]
                    }
                }
            }
        ],
    }
    patch_fake_archivesspace["archival_objects_by_uri"][archival_object["uri"]] = {
        "uri": archival_object["uri"],
        "external_ark_url": "",
    }
    monkeypatch.setattr(
        alchemist.arkminter, "mint_ark", lambda **kwargs: "ark:99999/abc123x"
    )

    assert alchemist.get_our_ark(archival_object) == "ark:99999/abc123x"
    assert (
        archival_object["external_ark_url"]
        == "https://resolver.example.edu/ark:99999/abc123x"
    )
