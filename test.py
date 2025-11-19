import requests
import json

# Your Gemini API configuration
API_KEY = "AIzaSyAf8D0-wztZoaKRCB4rU-R_2uHgZNaeM_Q"
API_URL = "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent"

def call_gemini(prompt):
    """
    Send a prompt to Google Gemini API and get response
    
    Args:
        prompt (str): The text prompt to send to Gemini
    
    Returns:
        str: The response text from Gemini
    """
    headers = {
        'Content-Type': 'application/json',
        'X-goog-api-key': API_KEY
    }
    
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": prompt
                    }
                ]
            }
        ]
    }
    
    try:
        response = requests.post(API_URL, headers=headers, json=payload)
        response.raise_for_status()  # Raise error for bad status codes
        
        result = response.json()
        
        # Extract the text from response
        if 'candidates' in result and len(result['candidates']) > 0:
            text = result['candidates'][0]['content']['parts'][0]['text']
            return text
        else:
            return "No response generated"
            
    except requests.exceptions.RequestException as e:
        return f"Error: {str(e)}"
    except (KeyError, IndexError) as e:
        return f"Error parsing response: {str(e)}"

# Test the function
if __name__ == "__main__":
    print("=== Gemini API Test ===\n")
    
    # Test prompt
    test_prompt = "Explain how AI works in a few words"
    print(f"Prompt: {test_prompt}\n")
    
    # Get response
    response = call_gemini(test_prompt)
    print(f"Response:\n{response}\n")
    
    # You can test with your own prompts
    print("\n=== Custom Test ===")
    custom_prompt = input("Enter your prompt (or press Enter to skip): ")
    
    if custom_prompt.strip():
        response = call_gemini(custom_prompt)
        print(f"\nResponse:\n{response}")