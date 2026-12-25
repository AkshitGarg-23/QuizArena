"""Gets quiz questions: from Gemini if an API key is set, otherwise from a built-in bank."""
import asyncio
import json
import os
import random

from google import genai

PROMPT = """Create {count} multiple-choice quiz questions about "{topic}".
Make them fun, suitable for a workplace, and of mixed difficulty.
Return ONLY a JSON list. Each item must look like:
{{"question": "...", "options": ["...", "...", "...", "..."], "answer": 0}}
where "answer" is the index (0-3) of the correct option."""

# Used when there is no API key or Gemini fails, so the game always works.
FALLBACK_QUESTIONS = [
    {"question": "Which planet is known as the Red Planet?", "options": ["Venus", "Mars", "Jupiter", "Mercury"], "answer": 1},
    {"question": "What does CPU stand for?", "options": ["Central Processing Unit", "Computer Personal Unit", "Central Program Utility", "Core Processing Unit"], "answer": 0},
    {"question": "How many minutes are in a full day?", "options": ["1240", "1440", "1600", "2400"], "answer": 1},
    {"question": "Which language is used to style web pages?", "options": ["HTML", "Python", "CSS", "SQL"], "answer": 2},
    {"question": "What is the largest ocean on Earth?", "options": ["Atlantic", "Indian", "Arctic", "Pacific"], "answer": 3},
    {"question": "Who painted the Mona Lisa?", "options": ["Van Gogh", "Leonardo da Vinci", "Picasso", "Michelangelo"], "answer": 1},
    {"question": "What is the chemical symbol for gold?", "options": ["Ag", "Gd", "Au", "Go"], "answer": 2},
    {"question": "What does HTTP stand for?", "options": ["HyperText Transfer Protocol", "High Transfer Text Protocol", "HyperText Transmission Process", "Host Text Transfer Protocol"], "answer": 0},
    {"question": "Which country hosted the 2016 Summer Olympics?", "options": ["China", "UK", "Brazil", "Japan"], "answer": 2},
    {"question": "How many sides does a hexagon have?", "options": ["5", "6", "7", "8"], "answer": 1},
    {"question": "What is the capital of Australia?", "options": ["Sydney", "Melbourne", "Canberra", "Perth"], "answer": 2},
    {"question": "Who created the Python programming language?", "options": ["Guido van Rossum", "James Gosling", "Dennis Ritchie", "Bjarne Stroustrup"], "answer": 0},
    {"question": "What is the square root of 144?", "options": ["11", "12", "13", "14"], "answer": 1},
    {"question": "Which gas do plants absorb from the air?", "options": ["Oxygen", "Nitrogen", "Carbon dioxide", "Helium"], "answer": 2},
    {"question": "What does AI stand for?", "options": ["Automated Internet", "Artificial Intelligence", "Advanced Interface", "Applied Information"], "answer": 1},
    {"question": "What is the smallest prime number?", "options": ["0", "1", "2", "3"], "answer": 2},
    {"question": "In which year was the first iPhone released?", "options": ["2005", "2007", "2009", "2010"], "answer": 1},
    {"question": "At sea level, water boils at how many degrees Celsius?", "options": ["90", "100", "110", "120"], "answer": 1},
    {"question": "Which data structure works on First In, First Out?", "options": ["Stack", "Queue", "Tree", "Graph"], "answer": 1},
    {"question": "How many bits are in a byte?", "options": ["4", "8", "16", "32"], "answer": 1},
    {"question": "Which is the fastest land animal?", "options": ["Lion", "Cheetah", "Horse", "Leopard"], "answer": 1},
    {"question": "Which language has the most native speakers?", "options": ["English", "Spanish", "Hindi", "Mandarin Chinese"], "answer": 3},
    {"question": "Which keyboard shortcut copies selected text?", "options": ["Ctrl + V", "Ctrl + X", "Ctrl + C", "Ctrl + Z"], "answer": 2},
    {"question": "Which planet has the most famous rings?", "options": ["Mars", "Saturn", "Earth", "Venus"], "answer": 1},
    {"question": "How many players does a cricket team have on the field?", "options": ["9", "10", "11", "12"], "answer": 2},
]


def is_valid(q):
    """Check that a question from Gemini has the exact shape the game expects."""
    return (
        isinstance(q, dict)
        and isinstance(q.get("question"), str)
        and isinstance(q.get("options"), list)
        and len(q["options"]) == 4
        and q.get("answer") in (0, 1, 2, 3)
    )


async def get_questions(topic, count):
    api_key = os.getenv("GEMINI_API_KEY")
    if api_key:
        try:
            client = genai.Client(api_key=api_key)
            response = await asyncio.wait_for(
                client.aio.models.generate_content(
                    model=os.getenv("GEMINI_MODEL", "gemini-2.5-flash"),
                    contents=PROMPT.format(count=count, topic=topic),
                    config={"response_mime_type": "application/json"},
                ),
                timeout=30,
            )
            questions = [q for q in json.loads(response.text) if is_valid(q)]
            if questions:
                return questions[:count]
        except Exception as error:
            print("Gemini failed, using fallback questions:", error)
    return random.sample(FALLBACK_QUESTIONS, min(count, len(FALLBACK_QUESTIONS)))
