import unittest

from nova.gpu import ComputeKernel
from nova.shaders import ShaderModule


class GpuRuntimeDescriptorTests(unittest.TestCase):
    def test_compute_kernel_valid(self):
        k = ComputeKernel('k', 'cpu-sim', (1, 1, 1), ('in', 'out'))
        k.validate()

    def test_compute_kernel_rejects_bad(self):
        with self.assertRaises(ValueError):
            ComputeKernel('k', 'bad', (1,1,1), ('in',)).validate()
        with self.assertRaises(ValueError):
            ComputeKernel('k', 'cpu-sim', (0,1,1), ('in',)).validate()

    def test_shader_module_valid_and_invalid(self):
        s = ShaderModule('s', 'compute', 'wgsl', 'main', '@compute fn main() {}')
        s.validate()
        with self.assertRaises(ValueError):
            ShaderModule('s', 'compute', 'bad', 'main', 'x').validate()
        with self.assertRaises(ValueError):
            ShaderModule('s', 'bad', 'wgsl', 'main', 'x').validate()


if __name__ == '__main__':
    unittest.main()
