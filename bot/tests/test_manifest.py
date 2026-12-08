import unittest
from pathlib import Path

import yaml

SETUP_URL = (
    "https://photon.codes/?utm_source=dify&utm_medium=integration&utm_campaign=credential_setup"
)


class ManifestTests(unittest.TestCase):
    def test_credential_setup_links_carry_dify_utm_parameters(self):
        group = yaml.safe_load(Path("group/photon_bot.yaml").read_text())
        self.assertEqual(
            {setting["name"]: setting["url"] for setting in group["settings"] if "url" in setting},
            {"api_key": SETUP_URL},
        )
