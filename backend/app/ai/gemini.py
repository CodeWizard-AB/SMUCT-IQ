# Import lru_cache to reuse the same model instance.
from functools import lru_cache

# Import LangChain's Google Gemini chat model.
from langchain_google_genai import ChatGoogleGenerativeAI

# Import our centralized application settings.
from backend.app.core.config import settings


# Create and cache the Gemini model client.
@lru_cache(maxsize=1)
def get_gemini_model() -> ChatGoogleGenerativeAI:

    # Check whether the Google API key is configured.
    if not settings.GOOGLE_API_KEY:

        # Stop execution with a clear configuration error.
        raise RuntimeError(
            "GOOGLE_API_KEY is not configured."
        )

    # Create the Gemini model using our application settings.
    model = ChatGoogleGenerativeAI(
        # Specify which Gemini model to use.
        model=settings.GEMINI_MODEL,

        # Provide the Google API key.
        google_api_key=settings.GOOGLE_API_KEY,

        # Control how creative the generated responses are.
        temperature=settings.AI_TEMPERATURE,

        # Limit the maximum number of tokens in the response.
        max_output_tokens=8192,

        # Request automatic retries for temporary failures.
        max_retries=2,
    )

    # Return the configured Gemini client.
    return model
