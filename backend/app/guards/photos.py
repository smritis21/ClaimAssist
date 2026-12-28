from app.config import settings
from app.guards.image_check import check_image
from app.llm.client import LLMClient


class ImageChecker:
    """Runs the photo authenticity check. Replaced by a fake in tests."""

    def __init__(self, llm=None):
        self.llm = llm

    def check(self, data: bytes, damage_description: str | None, claim_type: str | None = None) -> dict:
        return check_image(data, self.llm, damage_description, claim_type)


def get_image_checker() -> ImageChecker:
    return ImageChecker(LLMClient() if settings.check_photos_with_ai else None)
