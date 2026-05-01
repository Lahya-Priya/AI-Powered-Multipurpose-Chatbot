import os
import json
import uuid
import requests
import cohere
import torch
import re
from translate import Translator
from deep_translator import GoogleTranslator
from PIL import Image
from PyPDF2 import PdfReader
from django.core.files.storage import FileSystemStorage
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import csrf_exempt
from dotenv import load_dotenv
from diffusers import StableDiffusionPipeline
from bs4 import BeautifulSoup
from django.shortcuts import render, redirect
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from youtube_transcript_api import YouTubeTranscriptApi, TranscriptsDisabled, NoTranscriptFound

# Load .env variables
load_dotenv()

# API Keys
COHERE_API_KEY = os.getenv("COHERE_API_KEY", "your-cohere-key")
WEATHER_API_KEY = os.getenv("WEATHER_API_KEY", "your-weather-key")
NEWS_API_KEY = os.getenv("NEWS_API_KEY", "your-news-key")
SPOONACULAR_API_KEY = os.getenv("SPOONACULAR_API_KEY", "your-spoonacular-key")

# Initialize Cohere client
co = cohere.Client(COHERE_API_KEY)

# ✅ Initialize Stable Diffusion Pipeline (CPU)
pipe = StableDiffusionPipeline.from_pretrained(
    "runwayml/stable-diffusion-v1-5",
    torch_dtype=torch.float32
)
pipe = pipe.to("cpu")


# ✅ Home Chatbot View
def voice_chatbot_view(request):
    return render(request, 'voiceapp/index.html')


# ✅ Chatbot API View


@csrf_exempt
def get_bot_response(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            user_input = data.get("query", "").strip()
            language = data.get("language", "en")  # e.g., "kn" for Kannada

            if not user_input:
                return JsonResponse({"answer": "⚠️ No input provided."})

            # Step 1: Translate input to English if needed
            if language != "en":
                try:
                    translated_input = GoogleTranslator(source=language, target="en").translate(user_input)
                except Exception as e:
                    return JsonResponse({"answer": f"⚠️ Translation to English failed: {str(e)}"})
            else:
                translated_input = user_input

            # Step 2: Get English response from Cohere
            response = co.generate(
                model='command',
                prompt=translated_input,
                max_tokens=300,
                temperature=0.7
            )
            english_response = response.generations[0].text.strip()

            # Step 3: Translate English response back to user language
            if language != "en":
                try:
                    final_response = GoogleTranslator(source="en", target=language).translate(english_response)
                except Exception as e:
                    final_response = f"⚠️ Couldn't translate back to {language}: {english_response}"
            else:
                final_response = english_response

            return JsonResponse({"answer": final_response})

        except Exception as e:
            return JsonResponse({"answer": f"⚠️ Server error: {str(e)}"})


# ✅ Weather View
@csrf_exempt
def index_view(request):
    weather_response = None
    weather_icon_url = None

    if request.method == "POST":
        location = request.POST.get("location")
        lat = request.POST.get("lat")
        lon = request.POST.get("lon")
        query = location or f"{lat},{lon}"

        if query:
            try:
                url = f"http://api.weatherapi.com/v1/current.json?key={WEATHER_API_KEY}&q={query}"
                response = requests.get(url)
                data = response.json()

                if "current" in data:
                    temp = data["current"]["temp_c"]
                    condition = data["current"]["condition"]["text"]
                    icon = data["current"]["condition"]["icon"]
                    city = data["location"]["name"]
                    country = data["location"]["country"]
                    weather_response = f"{condition}, {temp}°C in {city}, {country}"
                    weather_icon_url = f"http:{icon}"
                else:
                    weather_response = "⚠️ Unable to fetch weather data."
            except Exception as e:
                weather_response = f"Weather error: {str(e)}"

    return render(request, "voiceapp/weather.html", {
        "weather_response": weather_response,
        "weather_icon_url": weather_icon_url
    })


# ✅ PDF Extractor
@csrf_exempt
def pdf_extractor_view(request):
    extracted_text = None

    if request.method == "POST" and request.FILES.get("doc_file"):
        uploaded_file = request.FILES["doc_file"]
        fs = FileSystemStorage()
        filename = fs.save(uploaded_file.name, uploaded_file)
        file_path = fs.path(filename)
        file_ext = os.path.splitext(filename)[1].lower()

        try:
            if file_ext == ".pdf":
                with open(file_path, "rb") as f:
                    reader = PdfReader(f)
                    extracted_text = "".join([page.extract_text() or "" for page in reader.pages])
            elif file_ext == ".txt":
                with open(file_path, "r", encoding="utf-8") as f:
                    extracted_text = f.read()
            else:
                extracted_text = "⚠️ Unsupported file type. Upload PDF or TXT only."
        except Exception as e:
            extracted_text = f"⚠️ Error reading file: {str(e)}"

    return render(request, "voiceapp/pdf_extractor.html", {
        "extracted_text": extracted_text
    })


# ✅ News View
@csrf_exempt
def news_view(request):
    news_articles = []
    try:
        url = f"https://newsapi.org/v2/top-headlines?sources=bbc-news,cnn,the-verge&apiKey={NEWS_API_KEY}"
        response = requests.get(url)
        data = response.json()

        if data.get("status") == "ok":
            news_articles = data.get("articles", [])[:10]
        else:
            news_articles = [{"title": f"API Error: {data.get('message', 'No message')}"}]
    except Exception as e:
        news_articles = [{"title": f"Exception: {str(e)}"}]

    return render(request, "voiceapp/news.html", {
        "news_articles": news_articles
    })


# ✅ Image Generator Page (GET)
@csrf_exempt
def image_generator_view(request):
    return render(request, "voiceapp/imagegen.html")


# ✅ Actual Image Generation (POST)
@csrf_exempt
def generate_image_view(request):
    image_path = None
    prompt = ""
    if request.method == "POST":
        prompt = request.POST.get("prompt", "")
        if prompt:
            try:
                image = pipe(prompt).images[0]
                image_name = f"generated_{uuid.uuid4().hex[:8]}.png"
                image_dir = os.path.join("media", "generated_images")
                os.makedirs(image_dir, exist_ok=True)
                image_path = os.path.join(image_dir, image_name)
                image.save(image_path)
            except Exception as e:
                return render(request, "voiceapp/imagegen.html", {
                    "error": f"Error generating image: {str(e)}",
                    "prompt": prompt
                })

    return render(request, "voiceapp/imagegen.html", {
        "image_url": "/" + image_path if image_path else None,
        "prompt": prompt
    })


# ✅ Speech UI
@csrf_exempt
def speech_page_view(request):
    return render(request, "voiceapp/speech.html")


# ✅ Summarizer
@csrf_exempt
def summarize_view(request):
    summary, error = None, None
    if request.method == "POST":
        text = ""
        if request.FILES.get("file"):
            uploaded_file = request.FILES["file"]
            ext = os.path.splitext(uploaded_file.name)[1].lower()
            fs = FileSystemStorage()
            filename = fs.save(uploaded_file.name, uploaded_file)
            path = fs.path(filename)
            try:
                if ext == ".pdf":
                    with open(path, 'rb') as f:
                        reader = PdfReader(f)
                        text = "".join([page.extract_text() or "" for page in reader.pages])
                elif ext in [".txt", ".csv"]:
                    with open(path, 'r', encoding='utf-8') as f:
                        text = f.read()
                else:
                    error = "Unsupported format."
            except Exception as e:
                error = str(e)
        elif request.POST.get("url"):
            url = request.POST.get("url").strip()
            try:
                res = requests.get(url)
                soup = BeautifulSoup(res.text, "lxml")
                text = " ".join([p.get_text() for p in soup.find_all('p')])
            except Exception as e:
                error = f"URL error: {str(e)}"

        if text and len(text) >= 250:
            try:
                result = co.summarize(text=text[:3000])
                summary = result.summary
            except Exception as e:
                error = f"Summarization error: {str(e)}"
        elif text:
            summary = text
        elif not error:
            error = "No valid input."

    return render(request, "voiceapp/summarize.html", {
        "summary": summary,
        "error": error
    })


@csrf_exempt
def recipe_view(request):
    recipes = []
    error = None
    fallback_used = False

    if request.method == "POST":
        ingredients = request.POST.get("ingredients")
        if ingredients:
            find_url = "https://api.spoonacular.com/recipes/findByIngredients"
            find_params = {
                "ingredients": ingredients,
                "number": 5,
                "ranking": 1,
                "apiKey": SPOONACULAR_API_KEY
            }

            try:
                res = requests.get(find_url, params=find_params)
                data = res.json()

                # 🧪 Debug: print raw API response
                print("🧪 Spoonacular response:", data)

                if isinstance(data, list):
                    for item in data:
                        recipe_id = item["id"]
                        info_url = f"https://api.spoonacular.com/recipes/{recipe_id}/information"
                        info_params = {
                            "apiKey": SPOONACULAR_API_KEY,
                            "includeNutrition": False
                        }
                        info_res = requests.get(info_url, params=info_params)
                        info_data = info_res.json()

                        recipes.append({
                            "title": info_data.get("title"),
                            "image": info_data.get("image"),
                            "instructions": info_data.get("instructions"),
                            "sourceUrl": info_data.get("sourceUrl")
                        })
                else:
                    error = f"⚠️ Spoonacular error: {data.get('message', 'Unknown error')}"
                    fallback_used = True

            except Exception as e:
                error = f"⚠️ Spoonacular API request error: {str(e)}"
                fallback_used = True

            # 🔄 Use Cohere AI fallback if Spoonacular fails
            if fallback_used and not recipes:
                try:
                    fallback_prompt = f"Suggest 3 detailed recipes using these ingredients: {ingredients}"
                    ai_response = co.generate(
                        model="command",
                        prompt=fallback_prompt,
                        max_tokens=250,
                        temperature=0.8
                    )
                    ai_text = ai_response.generations[0].text.strip()
                    recipes.append({"title": "AI Recipes", "instructions": ai_text})
                    error = "⚠️ Spoonacular failed. Using AI-based suggestions instead."

                except Exception as e:
                    error = f"⚠️ Cohere fallback error: {str(e)}"

    return render(request, "voiceapp/recipe.html", {
        "recipes": recipes,
        "error": error
    }) 

@csrf_exempt
def link_summarizer_view(request):
    summary, error = None, None

    if request.method == "POST":
        link = request.POST.get("link", "").strip()

        if "youtube.com" in link or "youtu.be" in link:
            # 🔍 Extract video ID
            video_id_match = re.search(r"(?:v=|\/)([0-9A-Za-z_-]{11})", link)
            video_id = video_id_match.group(1) if video_id_match else None

            if video_id:
                try:
                    # 📝 Get YouTube transcript
                    transcript_list = YouTubeTranscriptApi.get_transcript(video_id)
                    full_text = " ".join([entry['text'] for entry in transcript_list])

                    # ✂️ Summarize with Cohere
                    result = co.summarize(text=full_text[:3000])
                    summary = result.summary
                except (TranscriptsDisabled, NoTranscriptFound):
                    error = "⚠️ Transcript not available for this video."
                except Exception as e:
                    error = f"⚠️ YouTube error: {str(e)}"
            else:
                error = "⚠️ Invalid YouTube URL."
        else:
            # 🌐 Fallback for public article/audio/video page
            try:
                response = requests.get(link)
                soup = BeautifulSoup(response.text, "lxml")
                text = " ".join([p.get_text() for p in soup.find_all('p')])
                if len(text) >= 250:
                    result = co.summarize(text=text[:3000])
                    summary = result.summary
                else:
                    summary = text
            except Exception as e:
                error = f"⚠️ URL error: {str(e)}"

    return render(request, "voiceapp/link_summarizer.html", {
        "summary": summary,
        "error": error
    })
@csrf_exempt
def coding_assistant_view(request):
    answer = None
    error = None
    query = ""
    language = "Python"

    if request.method == "POST":
        query = request.POST.get("query", "")
        language = request.POST.get("language", "Python")

        if query:
            try:
                prompt = f"Write {language} code to: {query}"
                response = co.generate(
                    model="command",
                    prompt=prompt,
                    max_tokens=500,
                    temperature=0.6
                )
                answer = response.generations[0].text.strip()
            except Exception as e:
                error = f"⚠️ Error: {str(e)}"
        else:
            error = "Please provide a valid query."

    return render(request, "voiceapp/code_assistant.html", {
        "answer": answer,
        "error": error,
        "query": query,
        "language": language
    })
