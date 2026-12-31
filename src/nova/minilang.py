from __future__ import annotations
import ast
from typing import Any

# Minimal expression-to-NOVA-graph compiler (slice).
# Supports: int literals, names, + - * with i32 checked ops, let via assignments in a small DSL.

def _const(graph_nodes, name, value):
    graph_nodes.append({'id':name,'op':'core.const','version':1,'inputs':{},'outputs':{'value':'i32'},'attributes':{'value':int(value)}})
    return name

def _bin(graph_nodes, op, left, right, nid):
    graph_nodes.append({'id':nid,'op':op,'version':1,'inputs':{'left':f'{left}.value','right':f'{right}.value'},'outputs':{'value':'i32'}})
    return nid

class _Compiler(ast.NodeVisitor):
    def __init__(self):
        self.nodes=[]; self.env={}; self.tmp=0
    def fresh(self,p='t'):
        self.tmp+=1; return f'{p}{self.tmp}'
    def visit_Module(self, node):
        last=None
        for stmt in node.body:
            last=self.visit(stmt)
        if last is None:
            raise ValueError('empty program')
        return last
    def visit_Assign(self, node):
        if len(node.targets)!=1 or not isinstance(node.targets[0], ast.Name):
            raise ValueError('only simple name assignment supported')
        name=node.targets[0].id
        val=self.visit(node.value)
        self.env[name]=val
        return val
    def visit_Expr(self, node):
        return self.visit(node.value)
    def visit_Name(self, node):
        if node.id not in self.env:
            raise ValueError(f'unknown name: {node.id}')
        return self.env[node.id]
    def visit_Constant(self, node):
        if isinstance(node.value, bool):
            nid=self.fresh('c')
            self.nodes.append({'id':nid,'op':'core.const','version':1,'inputs':{},'outputs':{'value':'bool'},'attributes':{'value':bool(node.value)}})
            return nid
        if not isinstance(node.value, int):
            raise ValueError('only int/bool constants supported')
        return _const(self.nodes, self.fresh('c'), node.value)
    def visit_BinOp(self, node):
        left=self.visit(node.left); right=self.visit(node.right)
        op={ast.Add:'core.i32.add.checked', ast.Sub:'core.i32.sub.checked', ast.Mult:'core.i32.mul.checked'}.get(type(node.op))
        if not op: raise ValueError(f'unsupported op: {type(node.op).__name__}')
        return _bin(self.nodes, op, left, right, self.fresh('n'))
    def visit_Compare(self, node):
        if len(node.ops)!=1 or len(node.comparators)!=1:
            raise ValueError('only single comparison supported')
        left=self.visit(node.left); right=self.visit(node.comparators[0])
        op={ast.Eq:'core.i32.eq', ast.Lt:'core.i32.lt', ast.Gt:'core.i32.gt'}.get(type(node.ops[0]))
        if not op: raise ValueError('unsupported comparison')
        nid=self.fresh('cmp')
        self.nodes.append({'id':nid,'op':op,'version':1,'inputs':{'left':f'{left}.value','right':f'{right}.value'},'outputs':{'value':'bool'}})
        return nid
    def visit_IfExp(self, node):
        cond=self.visit(node.test); t=self.visit(node.body); f=self.visit(node.orelse)
        nid=self.fresh('sel')
        # output type inferred as i32 for this slice
        self.nodes.append({'id':nid,'op':'core.bool.select','version':1,'inputs':{'condition':f'{cond}.value','if_true':f'{t}.value','if_false':f'{f}.value'},'outputs':{'value':'i32'}})
        return nid
    def generic_visit(self, node):
        raise ValueError(f'unsupported syntax: {type(node).__name__}')


def compile_expression_program(source: str, *, module_name='minilang', result_name='result') -> dict[str, Any]:
    tree = ast.parse(source)
    c=_Compiler()
    out=c.visit(tree)
    return {
        'format':'nova.graph/0.1',
        'module': module_name,
        'graphs':[{'name':'main','nodes':c.nodes,'outputs':{result_name: f'{out}.value'}}]
    }
