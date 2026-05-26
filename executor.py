import subprocess
import os
import tempfile


def run_refal_in_docker(files_dict: dict, compiler: str) -> dict:
    with tempfile.TemporaryDirectory() as temp_dir:
        main_code = ""
        other_ref_code = ""
        has_main = False

        for filepath, content in files_dict.items():
            content = content or ""

            if filepath.endswith("main.ref"):
                has_main = True
                main_code = content
            elif filepath.endswith(".ref"):
                other_ref_code += f"\n\n* =========================================\n"
                other_ref_code += f"* --- ФАЙЛ: {filepath} ---\n"
                other_ref_code += f"* =========================================\n"
                other_ref_code += content
            else:
                full_path = os.path.join(temp_dir, filepath)
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, "w", encoding="utf-8") as f:
                    f.write(content)

        if not has_main:
            return {"stdout": "", "stderr": "Ошибка: В проекте должен быть файл main.ref (точка входа)", "status": 1}

        bundled_code = main_code + other_ref_code

        with open(os.path.join(temp_dir, "main.ref"), "w", encoding="utf-8") as f:
            f.write(bundled_code)

            if compiler == "refal5_lambda":
                compile_cmd = "rlmake main.ref && ./main"
            elif compiler == "refal5_pz":
                compile_cmd = "refc main.ref && refgo main"
            else:
                return {"stdout": "", "stderr": "Компилятор не поддерживается", "status": 1}

        docker_cmd = [
            "docker", "run", "--rm",
            "--platform", "linux/arm64",
            "--memory", "128m",
            "--network", "none",
            "-v", f"{temp_dir}:/app",
            "-w", "/app",
            "refal-env",
            "sh", "-c", f"{compile_cmd}"
        ]

        try:
            result = subprocess.run(docker_cmd, capture_output=True, text=True, timeout=10)
            return {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "status": result.returncode
            }
        except subprocess.TimeoutExpired:
            return {"stdout": "", "stderr": "Ошибка: Превышено время выполнения", "status": 124}
        except Exception as e:
            return {"stdout": "", "stderr": str(e), "status": 1}