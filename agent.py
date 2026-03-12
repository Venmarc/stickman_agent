import requests
import json
import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()
HF_TOKEN = os.getenv("HF_API_TOKEN")

print("DEBUG: Loaded token?", "Yes (hidden)" if HF_TOKEN else "NO - check .env")

if not HF_TOKEN:
    print("CRITICAL: HF_API_TOKEN missing in .env. Exiting.")
    exit(1)


def generate_script(topic):
    print(f"DEBUG: Starting generation for topic: {topic}")
    
    user_prompt = f"""
Create a 30-60 second funny stickman video script about: "{topic}"

Keep it 4-6 scenes with simple, clear actions.
Make it humorous and suitable for short vertical video (TikTok/Shorts style).

Output ONLY valid JSON — nothing else whatsoever.
No explanations, no markdown, no fences, no intro text, no outro text, no comments.
No trailing commas. Use compact format if possible.

Required format exactly:
{{
  "title": "short catchy title",
  "scenes": [
    {{"number":1,"description":"visual action description","dialogue":"spoken line or text overlay"}},
    {{"number":2,"description":"...","dialogue":"..."}}
  ]
}}
""".strip()

    url = "https://router.huggingface.co/v1/chat/completions"
    
    headers = {
        "Authorization": f"Bearer {HF_TOKEN}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "Qwen/Qwen2.5-7B-Instruct:fastest",
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a strict JSON-only response machine. "
                    "Respond with **nothing** except valid JSON. "
                    "No explanations, no markdown, no code blocks, no extra text, "
                    "no comments, no newlines outside of string values. "
                    "Never add trailing commas. "
                    "Always produce immediately parseable JSON. "
                    "Use compact formatting without unnecessary indentation."
                )
            },
            {"role": "user", "content": user_prompt}
        ],
        "max_tokens": 450,
        "temperature": 0.1,
        "top_p": 0.85
    }
    
    print("DEBUG: Sending request to:", url)
    print("DEBUG: Model:", payload["model"])
    
    try:
        response = requests.post(url, headers=headers, json=payload, timeout=90)
        print("DEBUG: Response status:", response.status_code)
        
        if response.status_code != 200:
            print("ERROR: Bad HTTP status")
            print("Full response:", response.text)
            return None
        
        result = response.json()
        raw_output = result["choices"][0]["message"]["content"].strip()
        print("DEBUG: Raw model output (first 400 chars):\n", raw_output[:400], "...\n")
        
        # Robust brace-matching extraction
        start = raw_output.find('{')
        if start == -1:
            print("ERROR: No opening { found in output")
            print("Full raw output:", raw_output)
            return None
        
        brace_count = 0
        end = -1
        for i in range(start, len(raw_output)):
            if raw_output[i] == '{':
                brace_count += 1
            elif raw_output[i] == '}':
                brace_count -= 1
                if brace_count == 0:
                    end = i + 1
                    break
        
        if end == -1:
            print("ERROR: Could not find matching closing }")
            print("Full raw output:", raw_output)
            return None
        
        json_str = raw_output[start:end]
        print("DEBUG: Extracted JSON block:\n", json_str, "\n")
        
        script = json.loads(json_str)
        print("SUCCESS: Parsed JSON cleanly")
        return script
        
    except requests.exceptions.RequestException as e:
        print("REQUEST EXCEPTION:", str(e))
        if 'response' in locals():
            print("Response text:", response.text)
        return None
    except json.JSONDecodeError as e:
        print("JSON DECODE ERROR:", str(e))
        if 'json_str' in locals():
            print("Problematic snippet:", json_str[max(0, e.pos-60):e.pos+60])
        return None
    except Exception as e:
        print("UNEXPECTED EXCEPTION:", str(e))
        return None


def generate_image_prompts(script):
    """
    Takes the parsed script JSON and generates one detailed image prompt per scene.
    Optimized for Flux.1-schnell or similar simple line-art / stickman models.
    """
    print("\nDEBUG: Generating image prompts from script...")
    
    if not script or "scenes" not in script:
        print("ERROR: Invalid script format - no scenes found")
        return None
    
    title = script.get("title", "Untitled Stickman Video")
    scenes = script["scenes"]
    
    prompts = []
    
    for scene in scenes:
        num = scene.get("number")
        desc = scene.get("description", "").strip()
        dialogue = scene.get("dialogue", "").strip()
        
        # Consistent, Flux-friendly prompt style
        base = (
            "simple black line art stickman, white background, high contrast, "
            "cartoonish style, clear expressive action, no shading, minimal details, "
            f"vertical 9:16 frame, scene {num}: {desc}"
        )
        
        if dialogue:
            base += f", large bold white text with black outline at bottom: \"{dialogue}\""
        
        # Flux parameters appended
        full_prompt = base + ", --style raw --ar 9:16 --v 6"
        
        prompts.append({
            "scene_number": num,
            "description": desc,
            "dialogue": dialogue,
            "image_prompt": full_prompt
        })
    
    print(f"SUCCESS: Generated {len(prompts)} image prompts")
    return prompts


# ────────────────────────────────────────────────
if __name__ == "__main__":
    topic = "stickman tries to impress his crush but everything goes wrong"
    print(f"\n=== FULL CHAIN TEST: {topic} ===\n")
    
    # Step 1: Generate script
    script = generate_script(topic)
    
    if script:
        print("\n" + "═"*60)
        print("               SCRIPT GENERATED SUCCESSFULLY")
        print("═"*60 + "\n")
        print(json.dumps(script, indent=2))
        
        # Step 2: Generate image prompts
        image_prompts = generate_image_prompts(script)
        
        if image_prompts:
            print("\n" + "═"*60)
            print("          IMAGE PROMPTS READY FOR GENERATION")
            print("═"*60 + "\n")
            for p in image_prompts:
                print(f"Scene {p['scene_number']}:")
                print(f"  Description: {p['description']}")
                print(f"  Dialogue:    {p['dialogue'] or '(no dialogue)'}")
                print(f"  Prompt:")
                print(f"  {p['image_prompt']}\n")
        else:
            print("Failed to generate image prompts")
    else:
        print("Script generation failed — cannot continue")