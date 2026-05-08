import os
import contextlib


def reset_mock_env():
    files_to_delete = [
        "etl_test.db",
        "mock_registry_state.json",
        # "logs/llm_history.log",
    ]

    print("=== Очистка тестового окружения ===")
    for file_path in files_to_delete:
        with contextlib.suppress(FileNotFoundError):
            os.remove(file_path)
            print(f"[УДАЛЕНО] {file_path}")
    print("=== Готово! Можем тестировать. ===")


if __name__ == "__main__":
    reset_mock_env()
