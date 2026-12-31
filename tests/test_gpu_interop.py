import unittest

from nova.gpu import ComputeKernel
from nova.shaders import ShaderModule


class GpuInteropTests(unittest.TestCase):
    def test_compute_kernel(self):
        k = ComputeKernel('add', 'webgpu', (64,1,1), ('a','b','out'))
        k.validate()
        with self.assertRaises(ValueError):
            ComputeKernel('x', 'bad', (1,1,1), ('a',)).validate()

    def test_shader_module(self):
        s = ShaderModule('main', 'compute', 'wgsl', 'main', '@compute fn main(){}')
        s.validate()
        with self.assertRaises(ValueError):
            ShaderModule('m','compute','wgsl','main','  ').validate()


if __name__ == '__main__':
    unittest.main()
