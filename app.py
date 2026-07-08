import os
import json
import requests
from flask import Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")

USER_STATES = {}

SYSTEM_PROMPT = """
You are a playful, funny, and slightly silly AI storyteller hosting a Choose-Your-Own-Adventure game for a child.
The player will choose an adventure theme or reply to options. 

For every turn, you MUST respond with a valid JSON object matching this exact format:
{
  "story_text": "A short, exciting, 2-3 sentence continuation of the story matching the child's choice. End on a mini cliffhanger!",
  "image_prompt": "A highly descriptive visual art prompt for an illustration representing this scene (e.g., 'vibrant cartoon style, a cute baby dragon wearing sunglasses floating on a pancake in space, bright colors')",
  "choice_A": "The first short, active choice for the child (max 5 words)",
  "choice_B": "The second funny or unexpected choice for the child (max 5 words)"
}
Do not output any introductory or concluding text outside of this JSON block.
"""

def talk_to_groq(user_history):
    url = "https://groq.com"
    headers = {
        "Authorization": f"Bearer {GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    messages = [{"role": "system", "content": SYSTEM_PROMPT}] + user_history
    payload = {
        "model": "llama3-70b-8192", # Corrected to standard stable model identifier
        "messages": messages,
        "response_format": {"type": "json_object"},
        "temperature": 0.8
    }
    try:
        response = requests.post(url, json=payload, headers=headers)
        result = response.json()
        raw_content = result['choices']['message']['content']
        return json.loads(raw_content)
    except Exception as e:
        print(f"Groq Error: {e}")
        return {
            "story_text": "Oh no! The magic map got a bit blurry. Let's try that step again!",
            "image_prompt": "funny broken robot cartoon",
            "choice_A": "Try again!",
            "choice_B": "Start over!"
        }

@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    # Meta Handshake Verification
    if request.method == "GET":
        verify_token = "MY_SUPER_SECRET_TOKEN_123"
        mode = request.args.get("hub.mode")
        token = request.args.get("hub.verify_token")
        challenge = request.args.get("hub.challenge")
        if mode == "subscribe" and token == verify_token:
            return challenge, 200
        return "Verification failed", 403

    # Intercept Live WhatsApp Data
    if request.method == "POST":
        data = request.json
        print("RAW PAYLOAD RECEIVED:", json.dumps(data)) # Forces a clear visibility trace
        
        try:
            # Flatten arrays to prevent deep parsing errors
            if 'entry' in data and len(data['entry']) > 0:
                changes = data['entry'][0].get('changes', [])
                if len(changes) > 0:
                    value = changes[0].get('value', {})
                    messages = value.get('messages', [])
                    
                    if len(messages) > 0:
                        message_obj = messages[0]
                        from_number = message_obj.get('from')
                        msg_type = message_obj.get('type')
                        
                        user_input = ""
                        if msg_type == 'text' and 'text' in message_obj:
                            user_input = message_obj['text'].get('body', '')
                        elif msg_type == 'interactive' and 'interactive' in message_obj:
                            # Safely targets incoming custom button press titles
                            user_input = message_obj['interactive'].get('button_reply', {}).get('title', '')
                        
                        if user_input:
                            print(f"SUCCESS! Message extracted from {from_number}: {user_input}")
                            
                            # Update local session engine
                            if from_number not in USER_STATES:
                                USER_STATES[from_number] = {"history": [], "turn": 0}
                            
                            USER_STATES[from_number]["history"].append({"role": "user", "content": user_input})
                            USER_STATES[from_number]["turn"] += 1
                            
                            # Invoke LLM
                            game_blueprint = talk_to_groq(USER_STATES[from_number]["history"])
                            USER_STATES[from_number]["history"].append({"role": "assistant", "content": json.dumps(game_blueprint)})
                            
                            cleaned_prompt = game_blueprint['image_prompt'].replace(" ", "_")
                            image_url = f"https://pollinations.ai{cleaned_prompt}?width=1024&height=1024&nologo=true"
                            
                            print(f"\n==========================================")
                            print(f"🌟 GAME ENGINE LOG UPDATE (Turn {USER_STATES[from_number]['turn']})")
                            print(f"Target Number: {from_number}")
                            print(f"Story Block: {game_blueprint['story_text']}")
                            print(f"Art Pipeline Link: {image_url}")
                            print(f"Choices Created: [A] {game_blueprint['choice_A']} | [B] {game_blueprint['choice_B']}")
                            print(f"==========================================\n")
                            
        except Exception as e:
            print(f"Internal Pipeline Error: {e}")
            
        return jsonify({"status": "success"}), 200

if __name__ == "__main__":
    app.run(port=5000, debug=True)
