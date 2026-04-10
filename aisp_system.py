from __future__ import annotations
from dataclasses import dataclass, asdict
from typing import Any, Dict, List, Optional, TextIO

# =========================
# AST 定義
# =========================

@dataclass
class Statement:
    pass

@dataclass
class SetStmt(Statement):
    var: str
    value: Any  # int, str, bool

@dataclass
class PrintStmt(Statement):
    value: Any  # var name or literal

@dataclass
class CallStmt(Statement):
    func: str

@dataclass
class IfStmt(Statement):
    left: Optional[str]          # variable name or None
    op: Optional[str]            # "==" or None
    right: Optional[Any]         # literal or None
    const_bool: Optional[bool]   # for "if true/false"
    body: List[Statement]

@dataclass
class LoopStmt(Statement):
    count: Any  # int or var name
    body: List[Statement]

Program = List[Statement]


# =========================
# NL → AISP (とても単純なルールベース)
# =========================

def nl_to_aisp(nl: str) -> str:
    """
    非常にシンプルなルールベース変換。
    実務レベルの自然言語理解ではなく、「AISP への入り口」としての例。
    """
    text = nl.strip().lower()

    # パターン 1: "set x to 5" / "set x = 5"
    if text.startswith("set "):
        # naive parsing: set <var> to <value>
        parts = text.split()
        # e.g. ["set", "x", "to", "5"]
        if len(parts) >= 4 and parts[2] in ("to", "="):
            var = parts[1]
            value = parts[3]
            return f"set {var} {value}"

    # パターン 2: "print hello 3 times"
    if "print" in text and "times" in text:
        # 例: "print hello 3 times"
        # 超ナイーブ: "print <word> <n> times"
        parts = text.split()
        try:
            idx_print = parts.index("print")
            idx_times = parts.index("times")
            word = parts[idx_print + 1]
            count = int(parts[idx_times - 1])
        except Exception:
            return "print \"could_not_parse\""
        aisp = []
        aisp.append(f"set msg \"{word}\"")
        aisp.append(f"loop {count}")
        aisp.append("  print msg")
        aisp.append("end")
        return "\n".join(aisp)

    # パターン 3: default → そのまま print
    return f'print "{nl}"'


# =========================
# AISP パーサ
# =========================

def parse_value(token: str) -> Any:
    # bool
    if token == "true":
        return True
    if token == "false":
        return False
    # 数値
    try:
        return int(token)
    except ValueError:
        pass
    # 文字列リテラル (簡易的に "xxx" の形を想定)
    if token.startswith('"') and token.endswith('"'):
        return token[1:-1]
    # それ以外は変数名として扱う
    return {"type": "var", "name": token}


def parse_aisp(code: str) -> Program:
    """
    AISP の簡易パーサ。if / loop のネストを処理する。
    """
    lines = [line.strip() for line in code.splitlines() if line.strip() and not line.strip().startswith("#")]

    def parse_block(pos: int) -> (List[Statement], int):
        stmts: List[Statement] = []
        i = pos
        while i < len(lines):
            line = lines[i]
            parts = line.split()
            if not parts:
                i += 1
                continue

            cmd = parts[0]

            if cmd == "set" and len(parts) >= 3:
                var = parts[1]
                value_token = " ".join(parts[2:])
                value = parse_value(value_token)
                stmts.append(SetStmt(var=var, value=value))
                i += 1
            elif cmd == "print" and len(parts) >= 2:
                value_token = " ".join(parts[1:])
                value = parse_value(value_token)
                stmts.append(PrintStmt(value=value))
                i += 1
            elif cmd == "call" and len(parts) == 2:
                stmts.append(CallStmt(func=parts[1]))
                i += 1
            elif cmd == "if":
                # サポートする形:
                # if <var> == <value>
                # if true / if false
                # if <var>
                left = None
                op = None
                right = None
                const_bool = None

                if len(parts) == 2 and parts[1] in ("true", "false"):
                    const_bool = (parts[1] == "true")
                elif len(parts) == 2:
                    left = parts[1]
                elif len(parts) >= 4 and parts[2] == "==":
                    left = parts[1]
                    right = parse_value(" ".join(parts[3:]))
                    op = "=="
                else:
                    raise ValueError(f"Unsupported if syntax: {line}")

                body, new_pos = parse_block(i + 1)
                stmts.append(IfStmt(left=left, op=op, right=right, const_bool=const_bool, body=body))
                i = new_pos
            elif cmd == "loop" and len(parts) >= 2:
                count = parse_value(" ".join(parts[1:]))
                body, new_pos = parse_block(i + 1)
                stmts.append(LoopStmt(count=count, body=body))
                i = new_pos
            elif cmd == "end":
                # ブロック終了
                return stmts, i + 1
            else:
                raise ValueError(f"Unknown or invalid command: {line}")
        return stmts, i

    program, _ = parse_block(0)
    return program


# =========================
# AST → JSON IR 変換
# =========================

def value_to_ir(v: Any) -> Any:
    # 変数参照かリテラルかを区別
    if isinstance(v, dict) and v.get("type") == "var":
        return {"type": "var", "name": v["name"]}
    elif isinstance(v, bool):
        return {"type": "literal", "value": v, "value_type": "bool"}
    elif isinstance(v, int):
        return {"type": "literal", "value": v, "value_type": "int"}
    elif isinstance(v, str):
        return {"type": "literal", "value": v, "value_type": "string"}
    else:
        return {"type": "unknown", "value": v}


def ast_to_ir(program: Program) -> List[Dict[str, Any]]:
    ir: List[Dict[str, Any]] = []

    def stmt_to_ir(stmt: Statement) -> List[Dict[str, Any]]:
        if isinstance(stmt, SetStmt):
            return [{
                "op": "set",
                "args": [stmt.var, value_to_ir(stmt.value)]
            }]
        elif isinstance(stmt, PrintStmt):
            return [{
                "op": "print",
                "args": [value_to_ir(stmt.value)]
            }]
        elif isinstance(stmt, CallStmt):
            return [{
                "op": "call",
                "args": [stmt.func]
            }]
        elif isinstance(stmt, IfStmt):
            # 条件の IR
            if stmt.const_bool is not None:
                cond_ir = {"type": "bool", "value": stmt.const_bool}
            elif stmt.op == "==":
                cond_ir = {
                    "type": "binary",
                    "left": {"type": "var", "name": stmt.left},
                    "op": "==",
                    "right": value_to_ir(stmt.right)
                }
            elif stmt.left is not None:
                cond_ir = {
                    "type": "var_truthy",
                    "var": stmt.left
                }
            else:
                cond_ir = {"type": "unknown"}

            body_ir: List[Dict[str, Any]] = []
            for s in stmt.body:
                body_ir.extend(stmt_to_ir(s))

            return [{
                "op": "if",
                "cond": cond_ir,
                "body": body_ir
            }]
        elif isinstance(stmt, LoopStmt):
            body_ir: List[Dict[str, Any]] = []
            for s in stmt.body:
                body_ir.extend(stmt_to_ir(s))
            return [{
                "op": "loop",
                "count": value_to_ir(stmt.count),
                "body": body_ir
            }]
        else:
            raise ValueError(f"Unknown stmt type: {stmt}")

    for s in program:
        ir.extend(stmt_to_ir(s))

    return ir


# =========================
# IR → トークナイザ（コンパイラ）
# =========================

@dataclass
class Token:
    opcode: str
    args: List[Any]
    debug: str


def compile_ir(ir_program: List[Dict[str, Any]]) -> List[Token]:
    tokens: List[Token] = []

    def emit(op: str, args: List[Any], debug: str):
        tokens.append(Token(opcode=op, args=args, debug=debug))

    def compile_value(v_ir: Dict[str, Any], debug_src: str):
        if v_ir["type"] == "literal":
            emit("PUSH_CONST", [v_ir["value"]], debug_src)
        elif v_ir["type"] == "var":
            emit("LOAD_VAR", [v_ir["name"]], debug_src)
        else:
            emit("PUSH_CONST", [None], debug_src)  # unknown を None として扱う

    def compile_cond(cond_ir: Dict[str, Any], cond_id: int):
        debug_src = f"cond#{cond_id}"
        if cond_ir["type"] == "bool":
            emit("PUSH_CONST", [cond_ir["value"]], debug_src)
        elif cond_ir["type"] == "binary" and cond_ir["op"] == "==":
            # left: var, right: value
            left = cond_ir["left"]   # var
            right = cond_ir["right"] # value ir
            emit("LOAD_VAR", [left["name"]], debug_src)
            compile_value(right, debug_src)
            emit("OP_EQ", [], debug_src)
        elif cond_ir["type"] == "var_truthy":
            emit("LOAD_VAR", [cond_ir["var"]], debug_src)
            emit("OP_TRUTHY", [], debug_src)
        else:
            # unknown condition -> always false
            emit("PUSH_CONST", [False], debug_src)

    def compile_block(block_ir: List[Dict[str, Any]]):
        for inst in block_ir:
            compile_inst(inst)

    cond_counter = 0
    loop_counter = 0

    def compile_inst(inst: Dict[str, Any]):
        nonlocal cond_counter, loop_counter
        op = inst["op"]

        if op == "set":
            var_name = inst["args"][0]
            val_ir = inst["args"][1]
            debug_src = f"set {var_name}"
            compile_value(val_ir, debug_src)
            emit("SET_VAR", [var_name], debug_src)

        elif op == "print":
            val_ir = inst["args"][0]
            debug_src = "print"
            compile_value(val_ir, debug_src)
            emit("PRINT", [], debug_src)

        elif op == "call":
            func = inst["args"][0]
            emit("CALL", [func], f"call {func}")

        elif op == "if":
            cond_ir = inst["cond"]
            body_ir = inst["body"]
            cond_id = cond_counter
            cond_counter += 1

            # 条件評価
            compile_cond(cond_ir, cond_id)
            # JUMP_IF_FALSE (ジャンプ先は後で埋める)
            jmp_index = len(tokens)
            emit("JUMP_IF_FALSE", [None], f"if cond#{cond_id} false jump")
            # 本体
            compile_block(body_ir)
            # ここが if ブロックの次の位置
            end_index = len(tokens)
            # ジャンプターゲットを埋め込む
            tokens[jmp_index].args[0] = end_index

        elif op == "loop":
            count_ir = inst["count"]
            body_ir = inst["body"]
            loop_id = loop_counter
            loop_counter += 1

            # ループカウンタ初期化
            debug_src = f"loop#{loop_id}"
            compile_value(count_ir, debug_src)
            emit("BEGIN_LOOP", [loop_id], debug_src)
            loop_start = len(tokens)
            # 本体
            compile_block(body_ir)
            # 1 回分終了、カウンタデクリメントと継続判定
            emit("LOOP_ITER", [loop_id], debug_src)
            # JUMP_IF_LOOP_CONTINUE (カウンタ>0ならループ先頭に戻る)
            emit("JUMP_IF_LOOP", [loop_start, loop_id], debug_src)

        else:
            raise ValueError(f"Unknown IR op: {op}")

    for inst in ir_program:
        compile_inst(inst)

    return tokens


# =========================
# VM & ロギング
# =========================

@dataclass
class VMState:
    pc: int
    env: Dict[str, Any]
    stack: List[Any]

@dataclass
class LogEntry:
    step: int
    pc_before: int
    pc_after: int
    instr: Token
    stack_before: List[Any]
    stack_after: List[Any]
    env_before: Dict[str, Any]
    env_after: Dict[str, Any]
    note: str
    error: bool


class AISPVM:
    def __init__(self, tokens: List[Token], output_file: Optional[TextIO] = None):
        """
        tokens: 実行するトークン列
        output_file: PRINT 命令の出力を追記するファイル (None の場合はターミナルのみ)
        """
        self.tokens = tokens
        self.state = VMState(pc=0, env={}, stack=[])
        self.logs: List[LogEntry] = []
        self.loop_counters: Dict[int, int] = {}
        self.output_file: Optional[TextIO] = output_file

    # --- 追加: 出力用メソッド ---
    def output(self, value: Any):
        """
        1回の PRINT 命令の出力を、ターミナルとファイル両方に書き込む。
        """
        # ターミナル
        print(value)

        # ファイル（指定されていれば）
        if self.output_file is not None:
            self.output_file.write(str(value) + "\n")
            self.output_file.flush()  # 即時反映したいなら

    def run(self):
        step = 0
        while 0 <= self.state.pc < len(self.tokens):
            instr = self.tokens[self.state.pc]
            pc_before = self.state.pc
            env_before = dict(self.state.env)
            stack_before = list(self.state.stack)
            note = ""
            error = False

            try:
                self.execute_instruction(instr)
            except Exception as e:
                note = f"ERROR: {e}"
                error = True
                # エラーが起きたら停止
                self.state.pc = len(self.tokens)

            pc_after = self.state.pc
            env_after = dict(self.state.env)
            stack_after = list(self.state.stack)

            log = LogEntry(
                step=step,
                pc_before=pc_before,
                pc_after=pc_after,
                instr=instr,
                stack_before=stack_before,
                stack_after=stack_after,
                env_before=env_before,
                env_after=env_after,
                note=note,
                error=error
            )
            self.logs.append(log)
            step += 1

    def execute_instruction(self, instr: Token):
        op = instr.opcode
        args = instr.args

        # 通常は 1 ステップ進める
        self.state.pc += 1

        if op == "PUSH_CONST":
            self.state.stack.append(args[0])

        elif op == "LOAD_VAR":
            name = args[0]
            if name not in self.state.env:
                raise RuntimeError(f"Variable '{name}' is not defined")
            self.state.stack.append(self.state.env[name])

        elif op == "SET_VAR":
            name = args[0]
            if not self.state.stack:
                raise RuntimeError("Stack underflow on SET_VAR")
            value = self.state.stack.pop()
            self.state.env[name] = value

        elif op == "PRINT":
            if not self.state.stack:
                raise RuntimeError("Stack underflow on PRINT")
            value = self.state.stack.pop()
            # 実際の出力
            print(value)   
            self.output(value)

        elif op == "OP_EQ":
            if len(self.state.stack) < 2:
                raise RuntimeError("Stack underflow on OP_EQ")
            right = self.state.stack.pop()
            left = self.state.stack.pop()
            self.state.stack.append(left == right)

        elif op == "OP_TRUTHY":
            if not self.state.stack:
                raise RuntimeError("Stack underflow on OP_TRUTHY")
            v = self.state.stack.pop()
            self.state.stack.append(bool(v))

        elif op == "JUMP_IF_FALSE":
            if not self.state.stack:
                raise RuntimeError("Stack underflow on JUMP_IF_FALSE")
            cond = self.state.stack.pop()
            target = args[0]
            if not cond:
                self.state.pc = target

        elif op == "BEGIN_LOOP":
            loop_id = args[0]
            if not self.state.stack:
                raise RuntimeError("Stack underflow on BEGIN_LOOP")
            count = self.state.stack.pop()
            if not isinstance(count, int):
                raise RuntimeError("Loop count must be int")
            self.loop_counters[loop_id] = count

        elif op == "LOOP_ITER":
            loop_id = args[0]
            if loop_id not in self.loop_counters:
                raise RuntimeError(f"Loop id {loop_id} not found")
            self.loop_counters[loop_id] -= 1

        elif op == "JUMP_IF_LOOP":
            target = args[0]
            loop_id = args[1]
            if self.loop_counters.get(loop_id, 0) > 0:
                self.state.pc = target

        elif op == "CALL":
            func = args[0]
            # シンプルなデモとして、いくつかのビルトイン関数を実装
            if func == "noop":
                pass
            else:
                raise RuntimeError(f"Unknown function '{func}'")

        else:
            raise RuntimeError(f"Unknown opcode '{op}'")


# =========================
# デモ用の helper
# =========================

def pretty_print_ir(ir_program: List[Dict[str, Any]]):
    import json
    print(json.dumps(ir_program, indent=2, ensure_ascii=False))


def pretty_print_logs(logs: List[LogEntry]):
    for log in logs:
        print(f"Step {log.step}: PC {log.pc_before} -> {log.pc_after}, OP={log.instr.opcode}, ARGS={log.instr.args}")
        print(f"  Stack: {log.stack_before} -> {log.stack_after}")
        print(f"  Env  : {log.env_before} -> {log.env_after}")
        if log.note:
            print(f"  Note : {log.note}")
        print()


# 簡単な main 的デモ
if __name__ == "__main__":
    # サンプル AISP プログラム
    aisp_code = """
set x 1
loop 3
  print x
  set x 2
end
if x == 2
  print "x is two"
end
"""

    print("=== AISP Code ===")
    print(aisp_code)

    program = parse_aisp(aisp_code)
    ir = ast_to_ir(program)

    print("\n=== IR (JSON) ===")
    pretty_print_ir(ir)

    tokens = compile_ir(ir)

    print("\n=== Tokens ===")
    for i, t in enumerate(tokens):
        print(i, t)

    print("\n=== Execution Output & Logs ===")
    vm = AISPVM(tokens)
    vm.run()

    print("\n=== Detailed Logs ===")
    pretty_print_logs(vm.logs)
