from django.urls import path
from .views import LoginView, HomeView, DriversView, DailyReportView, TransactionPostView    
urlpatterns = [
    path('accounts/login/', LoginView.as_view(), name='login'),
    path('', HomeView.as_view(), name='home'),
    path('drivers/', DriversView.as_view(), name='drivers'),
    path('daily-report/', DailyReportView.as_view(), name='daily_report'),
    path('transaction/create/', TransactionPostView.as_view(), name='transaction_create'),
]