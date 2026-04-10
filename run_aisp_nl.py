from aisp_system import nl_to_aisp, parse_aisp, ast_to_ir, compile_ir, AISPVM, pretty_print_ir, pretty_print_logs

if __name__ == "__main__":
    nl = "print hello 3 times"
    aisp_code = nl_to_aisp(nl)

    print("=== Natural Language ===")
    print(nl)
    print("\n=== Generated AISP ===")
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
