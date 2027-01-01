from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class Budgets:
    cpu_steps: int = 100_000
    memory_bytes: int = 1_000_000
    recursion_depth: int = 128
    file_ops: int = 0
    network_ops: int = 0
    device_ops: int = 0

    def validate(self) -> None:
        for name in ('cpu_steps','memory_bytes','recursion_depth','file_ops','network_ops','device_ops'):
            v=getattr(self,name)
            if not isinstance(v,int) or isinstance(v,bool) or v < 0:
                raise ValueError(f'{name} must be non-negative int')

class BudgetExceeded(RuntimeError):
    pass

class BudgetMeter:
    def __init__(self, budgets: Budgets):
        budgets.validate()
        self.budgets = budgets
        self.cpu_steps = 0
        self.memory_bytes = 0
        self.recursion_depth = 0
        self.file_ops = 0
        self.network_ops = 0
        self.device_ops = 0

    def _validate_charge(self, n: int) -> None:
        if type(n) is not int or n < 0:
            raise ValueError("budget charge must be a non-negative int")

    def _check(self, name: str, used: int, limit: int):
        if used > limit:
            raise BudgetExceeded(f'{name} budget exceeded: {used}>{limit}')

    def charge_cpu(self, n=1):
        self._validate_charge(n)
        new = self.cpu_steps + n
        self._check('cpu_steps', new, self.budgets.cpu_steps)
        self.cpu_steps = new

    def charge_memory(self, n):
        self._validate_charge(n)
        new = self.memory_bytes + n
        self._check('memory_bytes', new, self.budgets.memory_bytes)
        self.memory_bytes = new

    def enter_recursion(self):
        new = self.recursion_depth + 1
        self._check('recursion_depth', new, self.budgets.recursion_depth)
        self.recursion_depth = new

    def exit_recursion(self):
        self.recursion_depth = max(0, self.recursion_depth - 1)

    def charge_file(self, n=1):
        self._validate_charge(n)
        new = self.file_ops + n
        self._check('file_ops', new, self.budgets.file_ops)
        self.file_ops = new

    def charge_network(self, n=1):
        self._validate_charge(n)
        new = self.network_ops + n
        self._check('network_ops', new, self.budgets.network_ops)
        self.network_ops = new

    def charge_device(self, n=1):
        self._validate_charge(n)
        new = self.device_ops + n
        self._check('device_ops', new, self.budgets.device_ops)
        self.device_ops = new
