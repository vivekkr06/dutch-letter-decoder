import os
from dotenv import load_dotenv

load_dotenv()

NEBIUS_API_KEY = os.environ.get("NEBIUS_API_KEY", "")
NEBIUS_BASE_URL = os.environ.get("NEBIUS_BASE_URL", "https://api.tokenfactory.nebius.com/v1/")

# Defaults = cheapest sensible picks; overwrite after running evals/.
OCR_MODEL = os.environ.get("OCR_MODEL", "zai-org/GLM-5.3-Flash")
EXTRACT_MODEL = os.environ.get("EXTRACT_MODEL", "openai/gpt-oss-120b")

# Read the photo in N overlapping horizontal strips (1 = whole image). Strips keep small print sharp.
OCR_TILES = int(os.environ.get("OCR_TILES", "1"))

MAX_OUTPUT_TOKENS =int(os.environ.get("MAX_OUTPUT_TOKENS", "3000"))
