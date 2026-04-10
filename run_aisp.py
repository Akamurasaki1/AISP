from aisp_system import parse_aisp, ast_to_ir, compile_ir, AISPVM, pretty_print_ir, pretty_print_logs
import sys
from datetime import datetime

class TeeStdout:
    """ターミナルとファイルに同時に書く stdout ラッパー"""
    def __init__(self, original, file_obj):
        self.original = original
        self.file_obj = file_obj

    def write(self, s):
        self.original.write(s)
        self.file_obj.write(s)

    def flush(self):
        self.original.flush()
        self.file_obj.flush()

if __name__ == "__main__":
    # 実行ごとにログファイルを分けたい場合
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_filename = f"run_{ts}.log"

    with open(log_filename, "w", encoding="utf-8") as f:
        # stdout を差し替え（この with ブロックの中だけ）
        original_stdout = sys.stdout
        sys.stdout = TeeStdout(original_stdout, f)

        try:
            # --- ここから下は「全部出す版」と同じ ---

            aisp_code = """
set x 1
loop 3
  print x
  set x 5
end
if x == 2
  print "x is two"
if x != 2
  print "x is not two"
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

        finally:
            # stdout を元に戻す（他のコードへの影響を避ける）
            sys.stdout = original_stdout

    print(f"この実行の出力は {log_filename} に保存されました。")
