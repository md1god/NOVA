import unittest
from nova.media.descriptors import WindowConfig, AudioBuffer, AssetRef
from nova.media.input import InputState
from nova.media.animation import Keyframe, sample_linear
from nova.media.scene import SceneNode

class MediaRuntimeTests(unittest.TestCase):
    def test_window(self):
        w=WindowConfig('NOVA', 800, 600)
        self.assertEqual(w.width, 800)
    def test_audio_buffer(self):
        b=AudioBuffer(48000, 2, [0.0, 0.1])
        self.assertEqual(b.channels, 2)
    def test_asset_ref(self):
        a=AssetRef('texture', 'assets/a.png')
        self.assertEqual(a.kind, 'texture')
    def test_input_state(self):
        i=InputState(); i.begin_frame(); i.key_down('A')
        self.assertTrue(i.is_down('A')); self.assertTrue(i.was_pressed('A'))
        i.begin_frame(); self.assertFalse(i.was_pressed('A'))
        i.key_up('A'); self.assertTrue(i.was_released('A'))
    def test_animation_sample(self):
        frames=[Keyframe(0,0.0), Keyframe(10,10.0)]
        self.assertEqual(sample_linear(frames, 5), 5.0)
    def test_scene_graph(self):
        root=SceneNode('root'); child=SceneNode('cam')
        root.add(child); child.props['fov']=90
        self.assertIs(root.find('cam'), child)

if __name__ == '__main__':
    unittest.main()
