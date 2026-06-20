from google import genai
from google.genai import types
from google.genai.errors import APIError
import config

class Summarizer:
    def __init__(self):
        """Initialize the Summarizer client."""
        pass

    def generate_summary(self, transcript_text):
        """
        Generate an AI summary from the transcript using Gemini API.
        
        :param transcript_text: The complete formatted transcript.
        :return: String containing the summary, or an error message.
        """
        api_key = config.get_api_key()
        if not api_key:
            return (
                "Error: Google Gemini API Key is not set!\n\n"
                "Please configure your API Key using the Settings button in the application."
            )
        
        try:
            client = genai.Client(api_key=api_key)
            
            system_instruction = (
                "You are a helpful, professional administrative assistant. Your task is "
                "to analyze meeting transcripts and generate a concise summary. "
                "Always structure your output with these sections:\n"
                "1. Executive Summary: A short 2-3 sentence overview of the meeting.\n"
                "2. Key Discussion Points: Bulleted list of the main topics and ideas.\n"
                "3. Action Items: List of assignments detailing WHO is doing WHAT, and by WHEN (if mentioned).\n"
                "4. Decisions Made: Any agreement or final decisions reached during the meeting.\n\n"
                "If the transcript is empty or very short (like just greetings), state that there was not enough "
                "meaningful conversation to summarize."
            )
            
            prompt = f"Please summarize the following transcript:\n\n{transcript_text}"
            
            response = client.models.generate_content(
                model="gemini-1.5-flash",
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_instruction,
                )
            )
            
            if response.text:
                return response.text
            else:
                return "Error: Received an empty response from the Gemini API."
                
        except APIError as e:
            error_str = str(e)
            if e.code == 400 or "API_KEY_INVALID" in error_str or "API key not valid" in error_str:
                return "Error: The provided Gemini API Key is invalid. Please double check it in settings."
            return f"Gemini API Error: {error_str}"
        except Exception as e:
            return f"Error connecting to Gemini API: {str(e)}"
