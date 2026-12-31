// Minimal independent Rust subset evaluator (U18-3 slice).
// Mirrors the C++ subset case set (lit/add/sub/mul/eq).
#[derive(Clone)]
struct Node { op: &'static str, a: i64, b: i64 }
fn eval(n: &Node) -> i64 {
    match n.op {
        "lit" => n.a,
        "add" => n.a + n.b,
        "sub" => n.a - n.b,
        "mul" => n.a * n.b,
        "eq" => if n.a == n.b { 1 } else { 0 },
        _ => panic!("unsupported op"),
    }
}
fn main() {
    let cases = vec![
        (Node{op:"lit",a:7,b:0},7),
        (Node{op:"add",a:2,b:3},5),
        (Node{op:"sub",a:10,b:4},6),
        (Node{op:"mul",a:6,b:7},42),
        (Node{op:"eq",a:5,b:5},1),
        (Node{op:"eq",a:5,b:6},0),
    ];
    let mut fails = 0;
    for (n, want) in cases {
        let got = eval(&n);
        if got != want { eprintln!("FAIL {} got={} want={}", n.op, got, want); fails += 1; }
        else { println!("PASS {}={}", n.op, got); }
    }
    if fails != 0 { std::process::exit(1); }
    println!("NOVA_RUST_SUBSET_OK");
}
