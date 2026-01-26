
import ast
import sys
from typing import Any, Dict, List, Tuple

def read_lines(path: str) -> List[str]:
    with open(path, encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]



Stmt = Tuple


def parse_program(lines: List[str]) -> Dict[str, Any]:
    if not lines:
        raise SyntaxError("Empty program")

    # --- algoritm name ---
    if not lines[0].upper().startswith("ALGORITHM "):
        raise SyntaxError("Program must start with 'ALGORITHM <Name>'")
    name = lines[0].split(None, 1)[1].strip()

    # --- Input vars ---
    if len(lines) < 2 or not lines[1].upper().startswith("INPUT "):
        raise SyntaxError("Second line must be 'INPUT <vars>'")
    inputs = [v.strip() for v in lines[1][6:].split(",") if v.strip()]

    stmts, idx = parse_block(lines, 2, allow_return=True)

    returns = [s for s in stmts if s[0] == "return"]
    if len(returns) != 1:
        raise SyntaxError("Program must contain exactly one RETURN")

    return {
        "name": name,
        "inputs": inputs,
        "stmts": stmts,
    }


def parse_block(
    lines: List[str],
    start: int,
    allow_return: bool,
) -> Tuple[List[Stmt], int]:

    stmts: List[Stmt] = []
    i = start

    while i < len(lines):
        line = lines[i]
        upper = line.upper()

        if upper == "END IF" or upper == "END FOR":
            break

        if upper.startswith("SET "):
            var, expr = line[4:].split("=", 1)
            stmts.append(("set", var.strip(), expr.strip()))
            i += 1

        elif upper.startswith("FOR EACH "):
            parts = line.split()
            if len(parts) < 5 or parts[3].upper() != "IN":
                raise SyntaxError(f"Invalid FOR EACH: {line}")
            iterator, collection = parts[2], parts[4]
            body, i = parse_block(lines, i + 1, allow_return=False)
            if i >= len(lines) or lines[i].upper() != "END FOR":
                raise SyntaxError("Missing END FOR")
            stmts.append(("for", iterator, collection, body))
            i += 1

        elif upper.startswith("IF ") and upper.endswith(" THEN"):
            cond = line[3:-5].strip()
            body, i = parse_block(lines, i + 1, allow_return=False)
            if i >= len(lines) or lines[i].upper() != "END IF":
                raise SyntaxError("Missing END IF")
            stmts.append(("if", cond, body))
            i += 1

        elif upper.startswith("RETURN "):
            
            stmts.append(("return", line[7:].strip()))
            i += 1

        else:
            raise SyntaxError(f"Unknown statement: {line}")

    return stmts, i




def validate_program(program: Dict[str, Any]) -> None:
    defined = set(program["inputs"])

    def validate_expr(expr: str, scope: set):
        tree = ast.parse(expr, mode="eval")
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id not in scope:
                raise NameError(f"Variable '{node.id}' used before SET")
            if isinstance(node, FORBIDDEN_AST):
                raise ValueError(f"Illegal expression construct: {type(node).__name__}")

    def validate_block(stmts: List[Stmt], scope: set):
        for s in stmts:
            kind = s[0]

            if kind == "set":
                _, var, expr = s
                validate_expr(expr, scope)
                scope.add(var)

            elif kind == "if":
                _, cond, body = s
                validate_expr(cond, scope)
                validate_block(body, set(scope))

            elif kind == "for":
                _, it, coll, body = s
                if coll not in scope:
                    raise NameError(f"Undefined collection: {coll}")
                inner = set(scope)
                inner.add(it)
                validate_block(body, inner)

            elif kind == "return":
                validate_expr(s[1], scope)

    validate_block(program["stmts"], defined)




FORBIDDEN_AST = (
    ast.Call,
    ast.Attribute,
    ast.Lambda,
    ast.Dict,
    ast.List,
    ast.Set,
    ast.BoolOp,
)


class ExprEvaluator(ast.NodeVisitor):
    def __init__(self, env: Dict[str, Any]):
        self.env = env

    def visit_Expression(self, node):
        return self.visit(node.body)

    def visit_BinOp(self, node):
        l, r = self.visit(node.left), self.visit(node.right)
        if isinstance(node.op, ast.Add): return l + r
        if isinstance(node.op, ast.Sub): return l - r
        if isinstance(node.op, ast.Mult): return l * r
        if isinstance(node.op, ast.Div): return l / r
        if isinstance(node.op, ast.Mod): return l % r
        raise ValueError("Unsupported binary operator")

    def visit_Compare(self, node):
        if len(node.ops) != 1:
            raise ValueError("Chained comparisons not allowed")
        l, r = self.visit(node.left), self.visit(node.comparators[0])
        op = node.ops[0]
        if isinstance(op, ast.Gt): return l > r
        if isinstance(op, ast.Lt): return l < r
        if isinstance(op, ast.Eq): return l == r
        if isinstance(op, ast.GtE): return l >= r
        if isinstance(op, ast.LtE): return l <= r
        raise ValueError("Unsupported comparison")

    def visit_Name(self, node):
        return self.env[node.id]

    def visit_Constant(self, node):
        return node.value

    def visit_Subscript(self, node):
        return self.visit(node.value)[self.visit(node.slice)]

    def visit_UnaryOp(self, node):
        if isinstance(node.op, ast.USub):
            return -self.visit(node.operand)
        raise ValueError("Unsupported unary operator")

    def generic_visit(self, node):
        if isinstance(node, FORBIDDEN_AST):
            raise ValueError(f"Illegal expression construct: {type(node).__name__}")
        return super().generic_visit(node)


def eval_expr(expr: str, env: Dict[str, Any]):
    tree = ast.parse(expr, mode="eval")
    return ExprEvaluator(env).visit(tree)

#main execution errorrate-6

def execute(program: Dict[str, Any], inputs: Dict[str, Any]):
    env = dict(inputs)
    trace: List[str] = []

    def exec_block(stmts: List[Stmt]):
        for s in stmts:
            kind = s[0]

            if kind == "set":
                _, var, expr = s
                env[var] = eval_expr(expr, env)
                trace.append(f"SET {var} = {env[var]}")

            elif kind == "if":
                _, cond, body = s
                res = eval_expr(cond, env)
                trace.append(f"IF {cond} -> {res}")
                if res:
                    r = exec_block(body)
                    if r is not None:
                        return r

            elif kind == "for":
                _, it, coll, body = s
                for val in env[coll]:
                    old = env.get(it)
                    env[it] = val
                    trace.append(f"FOR {it} = {val}")
                    r = exec_block(body)
                    if r is not None:
                        return r
                    if old is None:
                        del env[it]
                    else:
                        env[it] = old

            elif kind == "return":
                value = eval_expr(s[1], env)
                trace.append(f"RETURN {value}")
                return value

        return None

    result = exec_block(program["stmts"])
    return result, trace


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "algo.algo"
    lines = read_lines(path)

    program = parse_program(lines)
    validate_program(program)

    inputs = {}
    for name in program["inputs"]:
        raw = input(f"Input {name}: ")
        inputs[name] = ast.literal_eval(raw)

    result, trace = execute(program, inputs)

    print("\nOutput:", result)
    print("Trace:")
    for t in trace:
        print(" ", t)


if __name__ == "__main__":
    main()