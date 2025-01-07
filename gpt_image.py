from openai import OpenAI
from dotenv import load_dotenv
import base64
import os

load_dotenv()

#OpenAI API 설정
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY") 
openai_client = OpenAI(api_key=OPENAI_API_KEY)

def encode_image(image_path):
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode("utf-8")

base64_image = encode_image("example.png")

response = openai_client.chat.completions.create(
    model="gpt-4o",
    response_format={ "type": "json_object" },
    messages=[
        {"role": "system", "content": "You are a helpful assistant designed to output JSON."},
        {"role": "user", "content": [
            {"type": "text", "text": "사과가 사진의 어느 방향에 있는지 알려줘."},
            {"type": "image_url", "image_url": {
                "url": f"data:image/png;base64,{base64_image}"}
            }  
        ]}
    ],
    temperature=0.0,
)

print(response.choices[0].message.content)