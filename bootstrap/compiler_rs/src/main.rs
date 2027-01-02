use std::io::{self, Read};
fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next();
    let mut s = String::new();
    io::stdin().read_to_string(&mut s).expect("stdin");
    let result = match mode.as_deref() {
        Some("--tokenize") => nova_compiler_subset::tokenize_subset(&s),
        _ => nova_compiler_subset::compile_subset(&s),
    };
    match result {
        Ok(v) => { println!("{}", nova_compiler_subset::canonical_json(&v)); }
        Err(e) => { eprintln!("line {}: {}", e.line, e.message); std::process::exit(1); }
    }
}
