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

        # Выбираем компилятор
        if compiler == "refal5_lambda":
            compile_cmd = "rlmake main.ref && ./main"
        elif compiler == "refal5_pz":
            compile_cmd = "refc main.ref && refgo main"
        else:
            return {"stdout": "", "stderr": "Компилятор не поддерживается", "status": 1}

        os.chmod(temp_dir, 0o777)

        docker_cmd = [
            "docker", "run", "--rm",
            "--platform", "linux/arm64",
            "--memory", "128m",
            "--network", "none",
            "-v", f"{temp_dir}:/app",
            "-w", "/app",
            "refal-env",
            "sh", "-c", f"{compile_cmd}; chmod -R 777 /app"
        ]

        try:
            result = subprocess.run(docker_cmd, capture_output=True, text=True, timeout=10)
            stdout_data = result.stdout
            stderr_data = result.stderr
            status_code = result.returncode
        except subprocess.TimeoutExpired:
            stdout_data = ""
            stderr_data = "Ошибка: Превышено время выполнения"
            status_code = 124
        except Exception as e:
            stdout_data = ""
            stderr_data = str(e)
            status_code = 1

        # 2. ЧИТАЕМ СГЕНЕРИРОВАННЫЕ ФАЙЛЫ ИЗ КОНТЕЙНЕРА
        generated_files = {}
        ignored_files = {"main.ref", "main", "main.rsl", "main.o", "main.c", "main.cpp"}

        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                if file in ignored_files or file.endswith((".rsl", ".o", ".c", ".cpp")):
                    continue

                full_path = os.path.join(root, file)
                rel_path = os.path.relpath(full_path, temp_dir)

                try:
                    with open(full_path, "r", encoding="utf-8") as f:
                        generated_files[rel_path] = f.read()
                except Exception:
                    pass

        return {
            "stdout": stdout_data,
            "stderr": stderr_data,
            "status": status_code,
            "generated_files": generated_files
        }