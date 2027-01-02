use std::collections::BTreeMap;

#[derive(Debug, Clone, PartialEq)]
pub enum Json {
    Null,
    Bool(bool),
    I64(i64),
    Str(String),
    Arr(Vec<Json>),
    Obj(BTreeMap<String, Json>),
}

fn json_escape(s: &str) -> String {
    let mut out = String::from("\"");
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '\r' => out.push_str("\\r"),
            '\t' => out.push_str("\\t"),
            c if c < ' ' => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

pub fn canonical_json(v: &Json) -> String {
    match v {
        Json::Null => "null".to_string(),
        Json::Bool(b) => if *b { "true".into() } else { "false".into() },
        Json::I64(n) => n.to_string(),
        Json::Str(s) => json_escape(s),
        Json::Arr(items) => {
            let mut s = String::from("[");
            for (i, it) in items.iter().enumerate() {
                if i > 0 { s.push(','); }
                s.push_str(&canonical_json(it));
            }
            s.push(']');
            s
        }
        Json::Obj(map) => {
            let mut s = String::from("{");
            for (i, (k, val)) in map.iter().enumerate() {
                if i > 0 { s.push(','); }
                s.push_str(&json_escape(k));
                s.push(':');
                s.push_str(&canonical_json(val));
            }
            s.push('}');
            s
        }
    }
}

#[derive(Debug, Clone, PartialEq)]
pub struct Error {
    pub line: usize,
    pub message: String,
}

fn err(line: usize, msg: impl Into<String>) -> Error {
    Error { line, message: msg.into() }
}

fn is_ident(s: &str) -> bool {
    let mut chars = s.chars();
    match chars.next() {
        Some(c) if c == '_' || c.is_ascii_alphabetic() => {}
        _ => return false,
    }
    chars.all(|c| c == '_' || c.is_ascii_alphanumeric())
}

fn is_qualified(s: &str) -> bool {
    !s.is_empty() && s.split('.').all(is_ident)
}

fn parse_i32(s: &str, line: usize) -> Result<i64, Error> {
    let n = s.parse::<i64>().map_err(|_| err(line, format!("invalid i32 literal: {s}")))?;
    if n < i32::MIN as i64 || n > i32::MAX as i64 {
        return Err(err(line, format!("i32 constant out of range: {s}")));
    }
    Ok(n)
}

fn parse_bool(s: &str, line: usize) -> Result<bool, Error> {
    match s {
        "true" => Ok(true),
        "false" => Ok(false),
        _ => Err(err(line, format!("invalid bool literal: {s}"))),
    }
}

fn parse_args(raw: &str, line: usize) -> Result<BTreeMap<String, Json>, Error> {
    let mut out = BTreeMap::new();
    let trimmed = raw.trim();
    if trimmed.is_empty() { return Ok(out); }
    for part in trimmed.split(',') {
        let part = part.trim();
        let (k, v) = part.split_once(':').ok_or_else(|| err(line, format!("invalid arg: {part}")))?;
        let k = k.trim();
        let v = v.trim();
        if !is_ident(k) { return Err(err(line, format!("invalid arg name: {k}"))); }
        if !is_qualified(v) { return Err(err(line, format!("invalid arg ref: {v}"))); }
        let v = if v.contains('.') { v.to_string() } else { format!("{v}.value") };
        if out.contains_key(k) { return Err(err(line, format!("duplicate argument: {k}"))); }
        out.insert(k.to_string(), Json::Str(v));
    }
    Ok(out)
}

pub fn tokenize_subset(source: &str) -> Result<Json, Error> {
    let mut tokens: Vec<Json> = Vec::new();
    let mut module_seen = false;
    let mut graph_open = false;
    for (idx, raw_line) in source.lines().enumerate() {
        let line_no = idx + 1;
        let line = raw_line.trim();
        if line.is_empty() || line.starts_with('#') { continue; }
        if !module_seen {
            if let Some(rest) = line.strip_prefix("module ") {
                let name = rest.trim();
                if !is_ident(name) { return Err(err(line_no, "invalid module name")); }
                let mut m = BTreeMap::new();
                m.insert("kind".into(), Json::Str("module".into()));
                m.insert("name".into(), Json::Str(name.into()));
                tokens.push(Json::Obj(m));
                module_seen = true;
                continue;
            }
            return Err(err(line_no, "expected module header"));
        }
        if !graph_open {
            if line.ends_with(" {") && line.starts_with("graph ") {
                let name = line["graph ".len()..line.len()-2].trim();
                if !is_ident(name) { return Err(err(line_no, "invalid graph name")); }
                let mut m = BTreeMap::new();
                m.insert("kind".into(), Json::Str("graph".into()));
                m.insert("name".into(), Json::Str(name.into()));
                tokens.push(Json::Obj(m));
                graph_open = true;
                continue;
            }
            return Err(err(line_no, "expected graph header"));
        }
        if line == "}" {
            let mut m = BTreeMap::new();
            m.insert("kind".into(), Json::Str("end".into()));
            tokens.push(Json::Obj(m));
            graph_open = false;
            continue;
        }
        if let Some(rest) = line.strip_prefix("input ") {
            let (name, ty) = rest.split_once(':').ok_or_else(|| err(line_no, "invalid input"))?;
            let name = name.trim(); let ty = ty.trim();
            if !is_ident(name) || (ty != "i32" && ty != "bool") { return Err(err(line_no, "unsupported input decl")); }
            let mut m = BTreeMap::new();
            m.insert("kind".into(), Json::Str("input".into()));
            m.insert("name".into(), Json::Str(name.into()));
            m.insert("type".into(), Json::Str(ty.into()));
            tokens.push(Json::Obj(m));
            continue;
        }
        if let Some(rest) = line.strip_prefix("out ") {
            let (name, v) = rest.split_once('=').ok_or_else(|| err(line_no, "invalid out"))?;
            let name = name.trim(); let v = v.trim();
            if !is_ident(name) || !is_qualified(v) { return Err(err(line_no, "invalid out")); }
            let v = if v.contains('.') { v.to_string() } else { format!("{v}.value") };
            let mut m = BTreeMap::new();
            m.insert("kind".into(), Json::Str("out".into()));
            m.insert("name".into(), Json::Str(name.into()));
            m.insert("ref".into(), Json::Str(v));
            tokens.push(Json::Obj(m));
            continue;
        }
        let (lhs, rhs) = line.split_once('=').ok_or_else(|| err(line_no, "unsupported statement"))?;
        let (name, ty) = lhs.split_once(':').ok_or_else(|| err(line_no, "invalid binding"))?;
        let name = name.trim(); let ty = ty.trim(); let rhs = rhs.trim();
        if !is_ident(name) { return Err(err(line_no, "invalid name")); }
        if let Some(lit) = rhs.strip_prefix("const ") {
            let lit = lit.trim();
            let value = match ty {
                "i32" => Json::I64(parse_i32(lit, line_no)?),
                "bool" => Json::Bool(parse_bool(lit, line_no)?),
                _ => return Err(err(line_no, "unsupported const type")),
            };
            let mut m = BTreeMap::new();
            m.insert("kind".into(), Json::Str("const".into()));
            m.insert("name".into(), Json::Str(name.into()));
            m.insert("type".into(), Json::Str(ty.into()));
            m.insert("value".into(), value);
            tokens.push(Json::Obj(m));
            continue;
        }
        let open = rhs.find('(').ok_or_else(|| err(line_no, "invalid op call"))?;
        if !rhs.ends_with(')') { return Err(err(line_no, "invalid op call")); }
        let op = rhs[..open].trim();
        let args_raw = &rhs[open+1..rhs.len()-1];
        if !is_qualified(op) { return Err(err(line_no, "invalid op name")); }
        let inputs_map = parse_args(args_raw, line_no)?;
        let mut m = BTreeMap::new();
        m.insert("kind".into(), Json::Str("call".into()));
        m.insert("name".into(), Json::Str(name.into()));
        m.insert("type".into(), Json::Str(ty.into()));
        m.insert("op".into(), Json::Str(op.into()));
        m.insert("args".into(), Json::Obj(inputs_map));
        tokens.push(Json::Obj(m));
    }
    if !module_seen { return Err(err(1, "expected module header")); }
    if graph_open { return Err(err(1, "unclosed graph")); }
    if !tokens.iter().any(|t| matches!(t, Json::Obj(m) if m.get("kind")==Some(&Json::Str("graph".into())))) {
        return Err(err(1, "missing graph"));
    }
    Ok(Json::Arr(tokens))
}

pub fn compile_subset(source: &str) -> Result<Json, Error> {
    let mut module_name: Option<String> = None;
    let mut graph_name: Option<String> = None;
    let mut graph_open = false;
    let mut inputs: Vec<Json> = Vec::new();
    let mut nodes: Vec<Json> = Vec::new();
    let mut outputs: BTreeMap<String, Json> = BTreeMap::new();

    for (idx, raw_line) in source.lines().enumerate() {
        let line_no = idx + 1;
        let line = raw_line.trim();
        if line.is_empty() || line.starts_with('#') { continue; }
        if module_name.is_none() {
            if let Some(rest) = line.strip_prefix("module ") {
                let name = rest.trim();
                if !is_ident(name) { return Err(err(line_no, "invalid module name")); }
                module_name = Some(name.to_string());
                continue;
            }
            return Err(err(line_no, "expected module header"));
        }
        if !graph_open {
            if line.ends_with(" {") && line.starts_with("graph ") {
                let name = line["graph ".len()..line.len()-2].trim();
                if !is_ident(name) { return Err(err(line_no, "invalid graph name")); }
                graph_name = Some(name.to_string());
                graph_open = true;
                continue;
            }
            return Err(err(line_no, "expected graph header"));
        }
        if line == "}" {
            graph_open = false;
            continue;
        }
        if let Some(rest) = line.strip_prefix("input ") {
            // input name: type
            let (name, ty) = rest.split_once(':').ok_or_else(|| err(line_no, "invalid input"))?;
            let name = name.trim(); let ty = ty.trim();
            if !is_ident(name) || (ty != "i32" && ty != "bool") { return Err(err(line_no, "unsupported input decl")); }
            let mut m = BTreeMap::new();
            m.insert("name".into(), Json::Str(name.into()));
            m.insert("type".into(), Json::Str(ty.into()));
            inputs.push(Json::Obj(m));
            continue;
        }
        if let Some(rest) = line.strip_prefix("out ") {
            let (name, v) = rest.split_once('=').ok_or_else(|| err(line_no, "invalid out"))?;
            let name = name.trim(); let v = v.trim();
            if !is_ident(name) || !is_qualified(v) { return Err(err(line_no, "invalid out")); }
            let v = if v.contains('.') { v.to_string() } else { format!("{v}.value") };
            outputs.insert(name.to_string(), Json::Str(v));
            continue;
        }
        // name: type = ...
        let (lhs, rhs) = line.split_once('=').ok_or_else(|| err(line_no, "unsupported statement"))?;
        let (name, ty) = lhs.split_once(':').ok_or_else(|| err(line_no, "invalid binding"))?;
        let name = name.trim(); let ty = ty.trim(); let rhs = rhs.trim();
        if !is_ident(name) { return Err(err(line_no, "invalid name")); }
        if let Some(lit) = rhs.strip_prefix("const ") {
            let lit = lit.trim();
            let value = match ty {
                "i32" => Json::I64(parse_i32(lit, line_no)?),
                "bool" => Json::Bool(parse_bool(lit, line_no)?),
                _ => return Err(err(line_no, "unsupported const type")),
            };
            let mut attrs = BTreeMap::new();
            attrs.insert("value".into(), value);
            let mut outs = BTreeMap::new();
            outs.insert("value".into(), Json::Str(ty.into()));
            let mut node = BTreeMap::new();
            node.insert("attributes".into(), Json::Obj(attrs));
            node.insert("id".into(), Json::Str(name.into()));
            node.insert("inputs".into(), Json::Obj(BTreeMap::new()));
            node.insert("op".into(), Json::Str("core.const".into()));
            node.insert("outputs".into(), Json::Obj(outs));
            node.insert("version".into(), Json::I64(1));
            nodes.push(Json::Obj(node));
            continue;
        }
        // op call: op.name(args)
        let open = rhs.find('(').ok_or_else(|| err(line_no, "invalid op call"))?;
        if !rhs.ends_with(')') { return Err(err(line_no, "invalid op call")); }
        let op = rhs[..open].trim();
        let args_raw = &rhs[open+1..rhs.len()-1];
        if !is_qualified(op) { return Err(err(line_no, "invalid op name")); }
        let inputs_map = parse_args(args_raw, line_no)?;
        let mut outs = BTreeMap::new();
        outs.insert("value".into(), Json::Str(ty.into()));
        let mut node = BTreeMap::new();
        node.insert("attributes".into(), Json::Obj(BTreeMap::new()));
        node.insert("id".into(), Json::Str(name.into()));
        node.insert("inputs".into(), Json::Obj(inputs_map));
        node.insert("op".into(), Json::Str(op.into()));
        node.insert("outputs".into(), Json::Obj(outs));
        node.insert("version".into(), Json::I64(1));
        nodes.push(Json::Obj(node));
    }

    let module_name = module_name.ok_or_else(|| err(1, "missing module"))?;
    if graph_name.is_none() { return Err(err(1, "missing graph")); }
    let graph_name = graph_name.unwrap();
    if graph_open { return Err(err(1, "unclosed graph")); }
    if outputs.is_empty() { return Err(err(1, "missing outputs")); }

    let mut graph = BTreeMap::new();
    graph.insert("name".into(), Json::Str(graph_name));
    if !inputs.is_empty() {
        let mut inp_obj = BTreeMap::new();
        // preserve order? inputs vector is in source order; represent as object by name
        // But graph inputs in NOVA format are an object keyed by name.
        for inp in inputs {
            if let Json::Obj(m) = inp {
                let name = match m.get("name") { Some(Json::Str(s)) => s.clone(), _ => continue };
                let ty = match m.get("type") { Some(Json::Str(s)) => s.clone(), _ => continue };
                let mut def = BTreeMap::new();
                def.insert("type".into(), Json::Str(ty));
                inp_obj.insert(name, Json::Obj(def));
            }
        }
        graph.insert("inputs".into(), Json::Obj(inp_obj));
    }
    graph.insert("nodes".into(), Json::Arr(nodes));
    let mut out_obj = BTreeMap::new();
    for (k,v) in outputs { out_obj.insert(k,v); }
    graph.insert("outputs".into(), Json::Obj(out_obj));

    let mut module = BTreeMap::new();
    module.insert("format".into(), Json::Str("nova.graph/0.1".into()));
    let mut graphs = Vec::new();
    graphs.push(Json::Obj(graph));
    module.insert("graphs".into(), Json::Arr(graphs));
    module.insert("module".into(), Json::Str(module_name));
    Ok(Json::Obj(module))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn compiles_core_subset_shape() {
        let src = "module m\ngraph main {\n  a: i32 = const 1\n  b: i32 = const 2\n  s: i32 = core.i32.add.checked(left: a, right: b)\n  out result = s\n}\n";
        let v = compile_subset(src).expect("compile");
        let json = canonical_json(&v);
        assert!(json.contains("\"format\":\"nova.graph/0.1\""));
        assert!(json.contains("\"module\":\"m\""));
        assert!(json.contains("\"core.i32.add.checked\""));
    }

    #[test]
    fn rejects_missing_module() {
        let err = compile_subset("graph main {\n}\n").unwrap_err();
        assert!(err.message.contains("expected module"));
    }
}
