from typing import Any
import asyncio
import json


class SandboxExecutor:
    """
    запуск в изолированной среде докера
    """

    def __init__(self, image_name: str = "genbi-sandbox:v1"):
        self.image_name = image_name

    async def run_isolated_code(
        self, generated_code: str, timeout_seconds: int = 30
    ) -> dict[str, Any]:
        """
        ВХОД:
          - generated_code (str): Текст Python-скрипта.
          - timeout_seconds (int): Жесткий лимит времени выполнения.

        ЧТО ДЕЛАЕТ ВНУТРИ:
          1. (Опционально) Прогоняет generated_code через модуль `ast` для блокировки опасных импортов (os, sys, subprocess).
          2. Поднимает временный контейнер
          3. Передает туда код.
          4. Перехватывает стандартный вывод (stdout).
          5. Ищет в stdout строку с валидным JSON.
          6. Уничтожает контейнер.

        ВЫХОД:
          - Dict[str, Any]: Словарь, где ключи — имена таблиц, а значения — списки словарей (строки данных).
            Пример: {"rates": [{"date": "2023-10", "usd": 90}], "metadata": [{"source": "cbr"}]}

        ИСКЛЮЧЕНИЯ:
          - RuntimeError: Если код упал с ошибкой (Traceback).
          - TimeoutError: Если скрипт завис.
          - ValueError: Если скрипт отработал, но не вернул JSON нужного формата.
        """

        wrapper_code = f"""
import json
import sys
import traceback

# импорты пользователя и код
{generated_code}

# исполнение
if __name__ == "__main__":
    try:
        # LLM должна написать функцию extract_data()
        result = extract_data()
        print("===GENBI_START===")
        print(json.dumps(result, default=str)) # default=str спасает от падения на датах/NaN
        print("===GENBI_END===")
    except Exception as e:
        print("===GENBI_ERROR===")
        traceback.print_exc(file=sys.stdout)
        print("===GENBI_ERROR_END===")
        sys.exit(1)
        """

        # команда доке
        docker_cmd = [
            "docker",
            "run",
            "--rm",
            "-i",
            "--memory=256m",
            "--cpus=0.5",
            "--network=bridge",
            "--security-opt",
            "no-new-privileges",
            "--cap-drop",
            "ALL",
            self.image_name,
            "python",
            "-",
        ]

        process = await asyncio.create_subprocess_exec(
            *docker_cmd,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            # stdin
            stdout, stderr = await asyncio.wait_for(
                process.communicate(input=wrapper_code.encode("utf-8")),
                timeout=timeout_seconds,
            )
        except asyncio.TimeoutError:
            process.kill()
            raise TimeoutError(
                f"ETL скрипт завис и был убит (лимит {timeout_seconds} сек)."
            )

        stdout_str = stdout.decode("utf-8")

        # Обработка ошибок внутри скрипта
        if "===GENBI_ERROR===" in stdout_str:
            error_trace = stdout_str.split("===GENBI_ERROR===")[1].split(
                "===GENBI_ERROR_END==="
            )[0]
            raise RuntimeError(f"Python Error in Sandbox:\n{error_trace.strip()}")

        if process.returncode != 0:
            stderr_str = stderr.decode("utf-8")
            raise RuntimeError(
                f"Container crashed (Code {process.returncode}):\n{stderr_str}"
            )

        # Извлечение JSON
        if "===GENBI_START===" not in stdout_str:
            raise ValueError(
                f"Скрипт не вернул ожидаемый маркер. Вывод: {stdout_str[:500]}"
            )

        json_str = (
            stdout_str.split("===GENBI_START===")[1].split("===GENBI_END===")[0].strip()
        )

        try:
            return json.loads(json_str)
        except json.JSONDecodeError:
            raise ValueError("Скрипт вернул невалидный JSON.")
