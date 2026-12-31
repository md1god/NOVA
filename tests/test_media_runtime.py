import unittest

from nova.media import AssetRef, AudioBuffer, WindowConfig


class MediaRuntimeTests(unittest.TestCase):
    def test_window_config(self):
        WindowConfig('NOVA', 800, 600).validate()
        with self.assertRaises(ValueError):
            WindowConfig('', 800, 600).validate()

    def test_audio_buffer(self):
        AudioBuffer(48000, 2, 1024).validate()
        with self.assertRaises(ValueError):
            AudioBuffer(0, 2, 1).validate()

    def test_asset_ref(self):
        AssetRef('image', 'sprites/player.png').validate()
        with self.assertRaises(ValueError):
            AssetRef('image', 'https://example.com/x.png').validate()


if __name__ == '__main__':
    unittest.main()
