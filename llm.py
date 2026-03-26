import os
import anthropic
from dotenv import load_dotenv

load_dotenv()

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

def call_model(user_input: str, system_prompt: str) -> str:
    """
    Calls Claude Haiku 4.5 with a system prompt and user input.
    Returns the text response as a string.
    """
    try:
        response = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=2048,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_input}
            ]
        )
        return response.content[0].text

    except anthropic.AuthenticationError:
        return "Error: Invalid Anthropic API key. Please check your .env file."
    except anthropic.RateLimitError:
        return "Error: Rate limit reached. Please wait a moment and try again."
    except anthropic.APIError as e:
        print(f"Anthropic API Error: {str(e)}")
        return f"Error communicating with strategy model: {str(e)}"
    except Exception as e:
        print(f"Unexpected Error: {str(e)}")
        return f"Unexpected error: {str(e)}"