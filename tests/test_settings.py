import os
import secrets
import unittest
from unittest.mock import patch

from db.connection import ConfigurationError, connection_options


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.options = {"DB_USER": "local_user", "DB_PASSWORD": secrets.token_hex()}

    def test_defaults(self):
        with patch.dict(os.environ, self.options, clear=True):
            options = connection_options()
        self.assertEqual(options["database"], "virtual_mouse_db")
        self.assertEqual(options["port"], 3306)

    def test_missing_configuration(self):
        for field in ["DB_USER", "DB_PASSWORD", "DB_HOST", "DB_NAME"]:
            with (
                self.subTest(field=field),
                patch.dict(os.environ, {**self.options, field: ""}, clear=True),
                self.assertRaisesRegex(ConfigurationError, field),
            ):
                connection_options()

    def test_invalid_port(self):
        for value in ["", "non-numeric", "-1", "0", "65536"]:
            with (
                self.subTest(port=value),
                patch.dict(os.environ, {**self.options, "DB_PORT": value}, clear=True),
                self.assertRaisesRegex(ConfigurationError, "DB_PORT"),
            ):
                connection_options()
