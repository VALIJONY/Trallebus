from django.shortcuts import render,redirect
from django.views import View
from .models import Bus, Transaction
from django.http import JsonResponse
from django.utils import timezone
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login
from django.db.models import Q, Sum,Max
from datetime import datetime,timedelta 
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
import json


# Create your views here.
class LoginView(View):
    def get(self, request):
        return render(request, 'login.html')
    
    def post(self, request):
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('home')
        else:
            return render(request, 'login.html', {'error': 'Foydalanuvchi nomi yoki parol noto‘g‘ri'})


from django.db.models.functions import ExtractHour
class HomeView(View):
    def get(self, request):
        # 1. Hozirgi vaqtni olish
        now = timezone.now() 
        local_now = timezone.localtime(now) 
        today = local_now.date() 

        # 2. Bugungi tranzaksiyalarni olish
        today_qs = Transaction.objects.filter(created_at__date=today)

        # STATISTIKA KARTALARI
        today_stats = today_qs.aggregate(total=Sum('passenger_count'))
        today_count = today_stats['total'] or 0

        # Haftalik
        start_week = today - timedelta(days=today.weekday())
        week_stats = Transaction.objects.filter(created_at__date__gte=start_week).aggregate(total=Sum('passenger_count'))
        week_count = week_stats['total'] or 0

        # Oylik
        start_month = today.replace(day=1)
        month_stats = Transaction.objects.filter(created_at__date__gte=start_month).aggregate(total=Sum('passenger_count'))
        month_count = month_stats['total'] or 0

        active_buses_count = today_qs.values('bus').distinct().count()
        total_buses_count = Bus.objects.count()


        hourly_data = {hour: 0 for hour in range(6, 24)}

        chart_qs = today_qs.annotate(
            hour=ExtractHour('synced_at')
        ).values('hour').annotate(
            count=Sum('passenger_count')
        ).order_by('hour')

        for entry in chart_qs:
            h = entry['hour']
            if h is not None and h in hourly_data:
                hourly_data[h] += entry['count']
  

        chart_labels = [f"{h:02d}:00" for h in hourly_data.keys()]
        chart_values = list(hourly_data.values())
        buses = Bus.objects.all()
        bus_list = []

        for bus in buses:
            bus_trans = today_qs.filter(bus=bus)
            
            # Jami yo'lovchi
            pax_count = bus_trans.aggregate(s=Sum('passenger_count'))['s'] or 0
            last_seen_obj = bus_trans.order_by('-synced_at').first()
            last_seen = last_seen_obj.synced_at if last_seen_obj else None
            
            is_active = False
            seconds_diff = 0
            
            if last_seen:
                if timezone.is_naive(last_seen):
                     last_seen = timezone.make_aware(last_seen)
                
                diff = now - last_seen
                seconds_diff = diff.total_seconds()
                
                if seconds_diff < 3600: 
                    is_active = True
            
            percent = 0
            if pax_count > 0:
                percent = min(int((pax_count / 1000) * 100), 100)
            
            color_class = "bg-blue-600"
            if percent < 30: color_class = "bg-red-500"
            elif percent < 70: color_class = "bg-yellow-400"
            else: color_class = "bg-green-500"


            bus_list.append({
                'number': bus.number,
                'driver_name': bus.driver_name,
                'today_count': pax_count,
                'last_seen': last_seen,
                'is_active': is_active,
                'percent': percent,
                'color_class': color_class
            })

        bus_list.sort(key=lambda x: (x['is_active'], x['today_count']), reverse=True)
        
        context = {
            'today_count': today_count,
            'week_count': week_count,
            'month_count': month_count,
            'active_buses': active_buses_count,
            'total_buses': total_buses_count,
            'chart_labels': chart_labels,
            'chart_data': chart_values,
            'bus_list': bus_list,
        }

        return render(request, 'home.html', context)


class DriversView(View):
    template_name = 'drivers.html'

    def get(self, request):
        buses = Bus.objects.all().order_by('-id')

        search_query = request.GET.get('search', '')
        
        if search_query:
            buses = buses.filter(
                Q(driver_name__icontains=search_query) | 
                Q(number__icontains=search_query) |
                Q(route__icontains=search_query) 
            )
        
        stats = {
            'total_count': Bus.objects.count(), 
            'active_cameras': Bus.objects.values('route').distinct().count(), 
            'current_view': buses.count()
        }

        context = {
            'buses': buses,
            'stats': stats,
            'search_query': search_query,
        }
        return render(request, self.template_name, context)

    def post(self, request):
        try:
            driver_name = request.POST.get('driver_name')
            number = request.POST.get('number')
            route = request.POST.get('route') 

            if driver_name and number and route:
                Bus.objects.create(
                    driver_name=driver_name,
                    number=number,
                    route=route 
                )
                return redirect('drivers')
            
        except Exception as e:
            print(f"Xatolik: {e}")
        
        return redirect('drivers')

class DailyReportView(View):
    template_name = 'daily_report.html'

    def get(self, request):
        date_str = request.GET.get('date')
        if date_str:
            try:
                selected_date = datetime.strptime(date_str, '%Y-%m-%d').date()
            except ValueError:
                selected_date = timezone.now().date()
        else:
            selected_date = timezone.now().date()

        # 2. Shu sanadagi tranzaksiyalarni filtrlash
        reports = Transaction.objects.filter(created_at__date=selected_date).values(
            'bus__number',          
            'bus__driver_name',     
            'bus__route'                
        ).annotate(
            total_passengers=Sum('passenger_count')     
        ).order_by('-total_passengers') 

        # 3. Umumiy statistika kartalari uchun
        total_passengers_day = reports.aggregate(Sum('total_passengers'))['total_passengers__sum'] or 0
        active_buses_count = reports.count() 
        
        # O'rtacha hisoblash
        avg_passengers = 0
        if active_buses_count > 0:
            avg_passengers = int(total_passengers_day / active_buses_count)

        # 4. Grafik uchun ma'lumot tayyorlash
        chart_labels = []
        chart_data = []
        for item in reports:
            chart_labels.append(f"Avtobus {item['bus__number']}")
            chart_data.append(item['total_passengers'])

        context = {
            'reports': reports,
            'selected_date': selected_date.strftime('%Y-%m-%d'),
            'stats': {
                'total': total_passengers_day,
                'active_buses': active_buses_count,
                'avg': avg_passengers
            },
            'chart_labels': chart_labels,
            'chart_data': chart_data,
        }
        return render(request, self.template_name, context)


            # ASOSIY FUNKSIYA
            
@method_decorator(csrf_exempt, name='dispatch')
class TransactionPostView(View):
    def post(self,request):
        try:
            data = {}
            if request.body:
                try:
                    data = json.loads(request.body)
                except json.JSONDecodeError:
                    data = request.POST
            else:
                data = request.POST

            print("KELGAN MA'LUMOT:", data) 
            bus_ip=data.get('bus_ip')
            passenger_count=data.get('passenger_count')
            
            if bus_ip and passenger_count:
                Transaction.objects.create(
                    bus=Bus.objects.get(route=bus_ip),
                    passenger_count=int(passenger_count),
                )
                return JsonResponse({'success': True})
            else:
                return JsonResponse({'success': False})
            print(data) 
        except Exception as e:
            print(f"Xatolik: {e}")
            return JsonResponse({'success': False})