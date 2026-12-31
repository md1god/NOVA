#include <cstdint>
#include <iostream>
#include <stdexcept>
#include <string>
#include <utility>
#include <vector>
// Minimal independent C++ subset evaluator (U18-3 slice).
// Supports: integer literal, add, sub, mul, eq for i32-like ints.
struct Node { std::string op; int64_t a=0; int64_t b=0; };
static int64_t eval(const Node& n){
    if(n.op=="lit") return n.a;
    if(n.op=="add") return n.a + n.b;
    if(n.op=="sub") return n.a - n.b;
    if(n.op=="mul") return n.a * n.b;
    if(n.op=="eq") return (n.a==n.b)?1:0;
    throw std::runtime_error("unsupported op");
}
int main(){
    std::vector<std::pair<Node,int64_t>> cases = {
        {{ "lit", 7, 0 }, 7},
        {{ "add", 2, 3 }, 5},
        {{ "sub", 10, 4 }, 6},
        {{ "mul", 6, 7 }, 42},
        {{ "eq", 5, 5 }, 1},
        {{ "eq", 5, 6 }, 0},
    };
    int fails=0;
    for(auto &c: cases){
        int64_t got=eval(c.first);
        if(got!=c.second){ std::cout << "FAIL " << c.first.op << " got=" << got << " want=" << c.second << "\n"; fails++; }
        else { std::cout << "PASS " << c.first.op << "=" << got << "\n"; }
    }
    if(fails){ return 1; }
    std::cout << "NOVA_CPP_SUBSET_OK\n";
    return 0;
}
