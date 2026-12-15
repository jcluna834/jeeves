from app.config import ExtractorMode, Settings
from app.services.extraction.base import ExtractedReceipt, ExtractionError, ReceiptExtractor
from app.services.extraction.demo import DemoExtractor

__all__ = ["ExtractedReceipt", "ExtractionError", "ReceiptExtractor", "build_extractor"]


def build_extractor(settings: Settings) -> ReceiptExtractor:
    """auto: Claude when an API key is configured, otherwise the demo cache.

    `claude` forces Claude even without ANTHROPIC_API_KEY (e.g. credentials from
    `ant auth login`); `demo` forces the cache.
    """
    use_claude = settings.extractor_mode == ExtractorMode.CLAUDE or (
        settings.extractor_mode == ExtractorMode.AUTO and settings.anthropic_api_key
    )
    if use_claude:
        import anthropic

        from app.services.extraction.claude import ClaudeExtractor

        client = anthropic.Anthropic(api_key=settings.anthropic_api_key)  # None -> SDK defaults
        return ClaudeExtractor(settings.anthropic_model, client)
    return DemoExtractor(settings.demo_cache_dir)
