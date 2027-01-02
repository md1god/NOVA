use std::io::{self, Read};
fn main() {
    let mut args = std::env::args().skip(1);
    let mode = args.next();
    let mut s = String::new();
    io::stdin().read_to_string(&mut s).expect("stdin");
    match mode.as_deref() {
        Some("--tokenize") => {
            let v = match nova_compiler_subset::tokenize_subset(&s) {
                Ok(v) => {
                    let mut m = std::collections::BTreeMap::new();
                    m.insert("ok".into(), v);
                    nova_compiler_subset::Json::Obj(m)
                }
                Err(e) => {
                    let mut em = std::collections::BTreeMap::new();
                    em.insert("line".into(), nova_compiler_subset::Json::I64(e.line as i64));
                    em.insert("message".into(), nova_compiler_subset::Json::Str(e.message));
                    let mut m = std::collections::BTreeMap::new();
                    m.insert("err".into(), nova_compiler_subset::Json::Obj(em));
                    nova_compiler_subset::Json::Obj(m)
                }
            };
            println!("{}", nova_compiler_subset::canonical_json(&v));
        }
        _ => match nova_compiler_subset::compile_subset(&s) {
            Ok(v) => { println!("{}", nova_compiler_subset::canonical_json(&v)); }
            Err(e) => { eprintln!("line {}: {}", e.line, e.message); std::process::exit(1); }
        }
    }
}
