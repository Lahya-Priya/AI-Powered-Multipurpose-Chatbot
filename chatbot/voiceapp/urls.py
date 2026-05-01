from django.urls import path
from . import views
from django.contrib.auth import views as auth_views  # ✅ Required import

urlpatterns = [
    path('', views.voice_chatbot_view, name='voice_chatbot'),
    path('voice/api/get_response/', views.get_bot_response, name='get_bot_response'),
    path("link-summary/", views.link_summarizer_view, name="link_summarizer"),
    path('weather/', views.index_view, name='weather'),
    path('news/', views.news_view, name='news'),
    path('pdf/', views.pdf_extractor_view, name='pdf_extractor'),
    path('imagegen/', views.image_generator_view, name='image_generator'),
    path('generate-image/', views.generate_image_view, name='generate_image'),
    path('speech/', views.speech_page_view, name='speech_io'),
    path('summarize/', views.summarize_view, name='summarizer'),
    path('recipes/', views.recipe_view, name='recipes'),
    path('code/', views.coding_assistant_view, name='code_assistant'),


    # ✅ Login/Logout
    path('login/', auth_views.LoginView.as_view(template_name='voiceapp/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
]
