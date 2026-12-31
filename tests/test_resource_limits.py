import unittest
from nova.limits import Budgets, BudgetMeter, BudgetExceeded

class BudgetTests(unittest.TestCase):
    def test_cpu_budget(self):
        m=BudgetMeter(Budgets(cpu_steps=2, memory_bytes=10, recursion_depth=2, file_ops=0, network_ops=0, device_ops=0))
        m.charge_cpu(); m.charge_cpu()
        with self.assertRaises(BudgetExceeded): m.charge_cpu()
    def test_file_network_device_denied_by_zero(self):
        m=BudgetMeter(Budgets())
        with self.assertRaises(BudgetExceeded): m.charge_file()
        with self.assertRaises(BudgetExceeded): m.charge_network()
        with self.assertRaises(BudgetExceeded): m.charge_device()
    def test_recursion(self):
        m=BudgetMeter(Budgets(recursion_depth=1, cpu_steps=10, memory_bytes=10))
        m.enter_recursion()
        with self.assertRaises(BudgetExceeded): m.enter_recursion()
        m.exit_recursion(); m.enter_recursion()

if __name__=='__main__': unittest.main()
