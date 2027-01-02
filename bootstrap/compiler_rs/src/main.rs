use std::io::{self, Read};
fn main() {
    let mut s = String::new();
    io::stdin().read_to_string(&mut s).expect("stdin");
    match nova_compiler_subset::compile_subset(&s) {
        Ok(v) => { println!("{}", nova_compiler_subset::canonical_json(&v)); }
        Err(e) => { eprintln!("line {}: {}", e.line, e.message); std::process::exit(1); }
    }
}
