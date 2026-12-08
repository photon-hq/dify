import unittest
from pathlib import Path

import yaml

SETUP_URL = (
    "https://photon.codes/?utm_source=dify&utm_medium=integration&utm_campaign=credential_setup"
)


class ManifestTests(unittest.TestCase):
    def test_author_and_name_match_across_manifest_provider_and_events(self):
        manifest = yaml.safe_load(Path("manifest.yaml").read_text())
        provider = yaml.safe_load(Path("provider/photon_trigger.yaml").read_text())
        self.assertEqual(provider["identity"]["name"], manifest["name"])
        self.assertEqual(provider["identity"]["author"], manifest["author"])
        for path in provider["events"]:
            with self.subTest(event=path):
                self.assertEqual(
                    yaml.safe_load(Path(path).read_text())["identity"]["author"], manifest["author"]
                )

    def test_credential_setup_links_carry_dify_utm_parameters(self):
        provider = yaml.safe_load(Path("provider/photon_trigger.yaml").read_text())
        credentials = provider["subscription_constructor"]["credentials_schema"]
        self.assertEqual(
            {name: field["url"] for name, field in credentials.items()},
            {"api_key": SETUP_URL, "project_id": SETUP_URL},
        )
