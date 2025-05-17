import os
import json
from openai import OpenAI
from dotenv import load_dotenv


load_dotenv()
# The newest OpenAI model is "gpt-4o" which was released May 13, 2024.
# Do not change this unless explicitly requested by the user
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
openai = OpenAI(api_key=OPENAI_API_KEY)

 
def analyze_interview_response(question, response, keywords=None):
    """
    Analyze an interview response using OpenAI
    
    Args:
        question (str): The interview question
        response (str): The user's response to analyze
        keywords (list): List of keywords that should be in the response
    
    Returns:
        tuple: (feedback, score) - feedback is a string, score is a number between 0-100
    """
    try:
        prompt = f"""
        You are an expert interview coach analyzing responses to job interview questions.
        
        Question: {question}

        Response: {response}
        
        Keywords that should be mentioned: {', '.join(keywords) if keywords else 'None specified'}
        
        Please provide:
        1. Detailed constructive feedback on the response
        2. A score from 0-100 evaluating response quality
        3. Suggestions for improvement
        
        Respond with JSON in this format:
        {{
            "feedback": "detailed feedback",
            "score": number between 0-100,
            "improvements": ["suggestion 1", "suggestion 2", etc.]
        }}
        """
        
        response = openai.chat.completions.create(
            model="gpt-4o",
            messages=[
                {"role": "system", "content": "You are an expert interview coach providing constructive feedback on interview responses."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"}
        )
        
        result = json.loads(response.choices[0].message.content)
        
        # Format the feedback with the improvements
        feedback = result["feedback"] + "\n\n" + "Suggestions for improvement:\n"
        for i, suggestion in enumerate(result["improvements"], 1):
            feedback += f"{i}. {suggestion}\n"
        
        return feedback, result["score"]
        
    except Exception as e:
        # Return a basic fallback analysis if OpenAI API fails
        return "I couldn't analyze your response due to a technical issue. Please try again.", 50
