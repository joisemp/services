from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = "core"

urlpatterns = [
    # Password Reset URLs with custom views
    path('password-reset/', 
         views.CustomPasswordResetView.as_view(), 
         name='password_reset'),
    
    path('password-reset/done/', 
         views.CustomPasswordResetDoneView.as_view(), 
         name='password_reset_done'),
    
    path('password-reset-confirm/<uidb64>/<token>/', 
         views.CustomPasswordResetConfirmView.as_view(), 
         name='password_reset_confirm'),
    
    path('password-reset-complete/', 
         views.CustomPasswordResetCompleteView.as_view(), 
         name='password_reset_complete'),
    
    path('people/', 
         views.PeopleListView.as_view(), 
         name='people_list'),
    
    path('people/create/', 
         views.PeopleCreateView.as_view(), 
         name='people_create'),
    
    path('people/regenerate-password/', 
         views.RegeneratePasswordView.as_view(), 
         name='regenerate_password'),
    
    path('people/generate-password/', 
         views.GeneratePasswordView.as_view(), 
         name='generate_password'),
    
    path('people/delete-user/', 
         views.DeleteUserView.as_view(), 
         name='delete_user'),

    path('people/toggle-phone-login/',
         views.TogglePhoneLoginView.as_view(),
         name='toggle_phone_login'),

    path('people/<slug:user_slug>/',
         views.PeopleDetailView.as_view(),
         name='people_detail'),
    
    path('updates/', 
         views.UpdateListView.as_view(), 
         name='updates'),
    
    path('login/', 
         views.CustomLoginView.as_view(), 
         name='login'),
    
    path('logout/', 
         views.custom_logout_view, 
         name='logout'),
    
    path('set-pin/', 
         views.SetPinView.as_view(), 
         name='set_pin'),
    
    path('spaces/', 
         views.SpaceListView.as_view(),
         name='space_list'),
    
    path('spaces/create/', 
         views.SpaceCreateView.as_view(), 
         name='space_create'),
    
    path('spaces/<slug:space_slug>/', 
         views.SpaceDetailView.as_view(), 
         name='space_detail'),
    
    path('spaces/<slug:space_slug>/edit/', 
         views.SpaceUpdateView.as_view(), 
         name='space_update'),
    
    path('spaces/<slug:space_slug>/delete/', 
         views.SpaceDeleteView.as_view(), 
         name='space_delete'),
    
    path('spaces/<slug:space_slug>/add-users/', 
         views.SpaceUserAddView.as_view(), 
         name='space_add_users'),
    
    path('spaces/<slug:space_slug>/remove-user/', 
         views.SpaceUserRemoveView.as_view(), 
         name='space_remove_user'),
    
    path('switch-space/', 
         views.SpaceSwitcherView.as_view(), 
         name='switch_space'),
    
    # FCM Token Registration API
    path('api/register-fcm-token/', 
         views.RegisterFCMTokenView.as_view(), 
         name='register_fcm_token'),
    
    # Firebase Configuration API
    path('api/firebase-config/', 
         views.FirebaseConfigView.as_view(), 
         name='firebase_config'),
]