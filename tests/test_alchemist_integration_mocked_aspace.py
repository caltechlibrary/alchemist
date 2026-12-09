import argparse

from types import SimpleNamespace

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
        alchemist,
        "publish_archival_object_access_files",
        lambda *args, **kwargs: published.append(kwargs),
    )
    monkeypatch.setattr(
        alchemist, "create_digital_object_file_versions", lambda *args: None
    )
    monkeypatch.setattr(alchemist.cascflow, "move_to_stage_3", lambda *args: None)
    published = []

    alchemist.main()

    assert published == [{"remove_leftovers": True}]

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
    monkeypatch.setattr(alchemist, "find_collection", lambda identifier: None)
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


RESOURCE = {"uri": "/repositories/2/resources/7", "id_0": "collection_1"}


def archival_object(number, component_id, external_ark_url=None):
    return {
        "uri": f"/repositories/2/archival_objects/{number}",
        "component_id": component_id,
        "external_ark_url": external_ark_url,
    }


def web_access_object(url, publish=True):
    return {
        "publish": publish,
        "file_versions": [{"use_statement": "Web-Access", "file_uri": url}],
    }


def use_fake_config(monkeypatch):
    monkeypatch.setattr(
        alchemist.cascflow.cascflow,
        "_config",
        lambda key, **kwargs: FAKE_CONFIG.get(key, kwargs.get("default")),
    )


def test_a_legacy_item_comes_from_the_archival_object_its_path_names(monkeypatch):
    use_fake_config(monkeypatch)
    item = alchemist.collection_item(
        archival_object(2, "aspace_1"),
        web_access_object("https://digital.example.edu/collections/collection_1/aspace_1/"),
        RESOURCE,
    )
    assert item == alchemist.CollectionItem(
        archival_object_uri="/repositories/2/archival_objects/2",
        component_id="aspace_1",
        web_access_url="https://digital.example.edu/collections/collection_1/aspace_1",
        legacy=True,
    )


def test_an_ark_item_comes_from_the_archival_object_holding_its_ark(monkeypatch):
    use_fake_config(monkeypatch)
    item = alchemist.collection_item(
        archival_object(
            3, "aspace_3", external_ark_url="https://resolver.example.edu/ark:99999/abc"
        ),
        web_access_object("https://digital.example.edu/ark:99999/abc"),
        RESOURCE,
    )
    assert item.archival_object_uri == "/repositories/2/archival_objects/3"
    assert not item.legacy


@pytest.mark.parametrize(
    ("archival_object_json", "digital_object"),
    [
        # its path names another collection
        (
            archival_object(1, "aspace_1"),
            web_access_object(
                "https://digital.example.edu/collections/collection_2/aspace_1"
            ),
        ),
        # its path names another component ID
        (
            archival_object(1, "aspace_1"),
            web_access_object(
                "https://digital.example.edu/collections/collection_1/aspace_9"
            ),
        ),
        # not published
        (
            archival_object(1, "aspace_1"),
            web_access_object(
                "https://digital.example.edu/collections/collection_1/aspace_1",
                publish=False,
            ),
        ),
        # another archival object holds its ARK
        (
            archival_object(
                3, "aspace_3", external_ark_url="https://resolver.example.edu/ark:99999/xyz"
            ),
            web_access_object("https://digital.example.edu/ark:99999/abc"),
        ),
    ],
)
def test_other_digital_objects_are_not_collection_items(
    monkeypatch, archival_object_json, digital_object
):
    use_fake_config(monkeypatch)
    assert (
        alchemist.collection_item(archival_object_json, digital_object, RESOURCE)
        is None
    )


def test_collection_items_come_from_the_collection_tree_in_batches(monkeypatch):
    use_fake_config(monkeypatch)
    numbers = list(range(1, 151))
    requests = []

    def fake_get(uri, params=None):
        requests.append((uri, params))
        if uri.endswith("/ordered_records"):
            uris = [{"ref": RESOURCE["uri"]}] + [
                {"ref": f"/repositories/2/archival_objects/{number}"}
                for number in numbers
            ]
            return SimpleNamespace(json=lambda: {"uris": uris})
        ids = [value for key, value in params if key == "id_set[]"]
        results = [
            {
                **archival_object(int(number), f"aspace_{int(number):03}"),
                "instances": [
                    {
                        "digital_object": {
                            "_resolved": web_access_object(
                                "https://digital.example.edu/collections/collection_1/"
                                f"aspace_{int(number):03}"
                            )
                        }
                    }
                ]
                if int(number) % 2
                else [],
            }
            for number in ids
        ]
        return SimpleNamespace(json=lambda: results, raise_for_status=lambda: None)

    monkeypatch.setattr(alchemist.cascflow, "archivesspace_get", fake_get)
    items = alchemist.get_collection_items(RESOURCE)

    assert [len([p for p in params if p[0] == "id_set[]"]) for _, params in requests[1:]] == [100, 50]
    assert len(items) == 75
    assert items[0].component_id == "aspace_001"


def item(component_id, legacy=True):
    return alchemist.CollectionItem(
        archival_object_uri=f"/repositories/2/archival_objects/{component_id}",
        component_id=component_id,
        web_access_url=f"https://digital.example.edu/collections/collection_1/{component_id}",
        legacy=legacy,
    )


ITEMS = [item("A"), item("B"), item("C"), item("D"), item("E", legacy=False)]


def test_without_a_limit_a_run_migrates_and_republishes_everything(monkeypatch):
    monkeypatch.setattr(alchemist, "has_legacy_files", lambda item: item.component_id != "B")
    selected, skipped = alchemist.select_collection_items(ITEMS, None)
    assert [item.component_id for item in selected] == ["A", "C", "D", "E"]
    assert [item.component_id for item in skipped] == ["B"]


def test_a_limit_counts_migrations_only_and_republishes_nothing(monkeypatch):
    monkeypatch.setattr(alchemist, "has_legacy_files", lambda item: item.component_id != "B")
    selected, skipped = alchemist.select_collection_items(ITEMS, 2)
    assert [item.component_id for item in selected] == ["A", "C"]
    assert [item.component_id for item in skipped] == ["B"]


def test_a_collection_run_carries_on_past_a_failure_then_raises(monkeypatch):
    config_with_cdn = {**FAKE_CONFIG, "ALCHEMIST_CLOUDFRONT_DISTRIBUTION_ID": "E1"}
    monkeypatch.setattr(
        alchemist.cascflow.cascflow,
        "_config",
        lambda key, **kwargs: config_with_cdn.get(key, kwargs.get("default")),
    )
    monkeypatch.setattr(alchemist, "get_collection_items", lambda resource: ITEMS)
    monkeypatch.setattr(alchemist, "has_legacy_files", lambda item: True)
    monkeypatch.setattr(alchemist, "get_archival_object", lambda uri: {"uri": uri})
    monkeypatch.setattr(
        alchemist, "is_archival_object_eligible_for_metadata_update", lambda ao: True
    )
    updated = []

    def update(archival_object):
        if archival_object["uri"].endswith("/B"):
            raise RuntimeError("simulated failure")
        updated.append(archival_object["uri"].rsplit("/", 1)[-1])
        return "ark:99999/x"

    monkeypatch.setattr(alchemist, "update_archival_object_metadata", update)
    invalidations = []
    monkeypatch.setattr(
        alchemist.cascflow,
        "invalidate_cloudfront_paths",
        lambda distribution, paths: invalidations.append((distribution, paths)),
    )

    with pytest.raises(RuntimeError, match="ITEMS FAILED: B"):
        alchemist.update_collection_metadata(RESOURCE, None)

    assert updated == ["A", "C", "D", "E"]
    assert invalidations == [("E1", ["/ark:99999/*"])]


def test_a_limit_is_refused_for_a_single_item(monkeypatch, tmp_path):
    patch_config_and_args(monkeypatch, tmp_path, "metadata", "aspace_1")
    monkeypatch.setattr(
        alchemist.parser,
        "parse_args",
        lambda: argparse.Namespace(
            command="execute",
            target="metadata",
            context="aspace_1",
            limit=5,
            settings=(tmp_path / "settings.ini").as_posix(),
        ),
    )
    monkeypatch.setattr(alchemist, "find_collection", lambda identifier: None)
    with pytest.raises(RuntimeError, match="only to a collection identifier"):
        alchemist.main()
