import unittest
from pathlib import Path

import yaml

SETUP_URL = (
    "https://photon.codes/?utm_source=dify&utm_medium=integration&utm_campaign=credential_setup"
)


class ManifestTests(unittest.TestCase):
    def test_author_and_name_match_across_manifest_provider_and_tools(self):
        manifest = yaml.safe_load(Path("manifest.yaml").read_text())
        provider = yaml.safe_load(Path("provider/photon.yaml").read_text())
        self.assertEqual(provider["identity"]["name"], manifest["name"])
        self.assertEqual(provider["identity"]["author"], manifest["author"])
        for path in provider["tools"]:
            with self.subTest(tool=path):
                self.assertEqual(
                    yaml.safe_load(Path(path).read_text())["identity"]["author"], manifest["author"]
                )

    def test_credential_setup_links_carry_dify_utm_parameters(self):
        provider = yaml.safe_load(Path("provider/photon.yaml").read_text())
        self.assertEqual(
            {name: field["url"] for name, field in provider["credentials_for_provider"].items()},
            {"api_key": SETUP_URL, "project_id": SETUP_URL},
        )
