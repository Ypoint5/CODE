"""Application startup entrypoint."""

from app.config import load_config


def main() -> dict[str, str]:
    config = load_config()
    return {
        "app": "stu",
        "db_path": config.db_path,
        "llm_provider": config.llm_provider,
        "tts_provider": config.tts_provider,
    }


if __name__ == "__main__":
    print(main())
