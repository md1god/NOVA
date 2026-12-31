#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Op { Lit(i64), Add(i64,i64), Sub(i64,i64), Mul(i64,i64), Eq(i64,i64) }

pub fn eval(op: &Op) -> i64 {
    match op {
        Op::Lit(v) => *v,
        Op::Add(a,b) => a + b,
        Op::Sub(a,b) => a - b,
        Op::Mul(a,b) => a * b,
        Op::Eq(a,b) => if a==b {1} else {0},
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn subset_cases() {
        let cases = vec![
            (Op::Lit(7),7),
            (Op::Add(2,3),5),
            (Op::Sub(10,4),6),
            (Op::Mul(6,7),42),
            (Op::Eq(5,5),1),
            (Op::Eq(5,6),0),
        ];
        for (op, want) in cases { assert_eq!(eval(&op), want); }
    }
}
