import os
import tempfile
import unittest


class ProviderSelectionTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        os.environ["JAC_DATABASE_PATH"] = f"{self.temp_dir.name}/provider-test.db"

    def tearDown(self) -> None:
        for key in [
            "JAC_DATABASE_PATH",
            "JAC_LLM_PROVIDER",
            "JAC_SPREADSHEET_SINK",
            "JAC_OPENAI_API_KEY",
            "JAC_OPENAI_MODEL",
            "JAC_FEISHU_APP_ID",
            "JAC_FEISHU_APP_SECRET",
            "JAC_FEISHU_APP_TOKEN",
            "JAC_FEISHU_CANDIDATE_TABLE_ID",
            "JAC_FEISHU_MAIN_TABLE_ID",
            "JAC_FEISHU_REVIEW_TABLE_ID",
        ]:
            os.environ.pop(key, None)
        self.temp_dir.cleanup()

    def test_openai_and_feishu_fallback(self) -> None:
        os.environ["JAC_LLM_PROVIDER"] = "openai"
        os.environ["JAC_SPREADSHEET_SINK"] = "feishu"

        from app.api.dependencies import get_llm_provider, get_spreadsheet_sink
        from app.infrastructure.config.settings import get_settings
        from app.infrastructure.llm.mock import MockLLMProvider
        from app.infrastructure.sinks.local import LocalSpreadsheetSink

        get_settings.cache_clear()
        get_llm_provider.cache_clear()
        get_spreadsheet_sink.cache_clear()

        llm = get_llm_provider()
        sink = get_spreadsheet_sink()

        self.assertIsInstance(llm, MockLLMProvider)
        self.assertIsInstance(sink, LocalSpreadsheetSink)

    def test_missing_fields_report(self) -> None:
        from app.infrastructure.config.settings import get_settings

        get_settings.cache_clear()
        settings = get_settings()
        self.assertIn("JAC_OPENAI_API_KEY", settings.missing_openai_fields())
        self.assertIn("JAC_OPENAI_MODEL", settings.missing_openai_fields())
        self.assertIn("JAC_FEISHU_APP_ID", settings.missing_feishu_fields())


if __name__ == "__main__":
    unittest.main()
