from django.shortcuts import render
from .models import TelegramAlert, AlertKeyword
from django.http import JsonResponse, HttpResponse
from django.core.mail import send_mail
from django.utils.timezone import now, timedelta
from django.db.models import Count, Q
from django.db.models.functions import TruncDate, TruncHour
from django.contrib.auth.decorators import login_required
from django.template.loader import get_template
from django.utils.dateparse import parse_date
import csv
import json

# Try importing pisa for PDF generation
try:
    from xhtml2pdf import pisa
except ImportError:
    pisa = None

# Create your views here.

@login_required(login_url='login')
def alert_list(request):
    severity = request.GET.get('severity')
    keyword_query = request.GET.get('keyword')
    start_date = request.GET.get('start_date')
    end_date = request.GET.get('end_date')

    alerts = TelegramAlert.objects.all()

    if severity:
        alerts = alerts.filter(severity=int(severity))

    if keyword_query:
        alerts = alerts.filter(Q(keyword__icontains=keyword_query) | Q(message_text__icontains=keyword_query))

    if start_date:
        alerts = alerts.filter(date_detected__date__gte=parse_date(start_date))
    if end_date:
        alerts = alerts.filter(date_detected__date__lte=parse_date(end_date))

    alerts = alerts.order_by('-date_detected')

    # --- AJAX Polling Support (Returns JSON) ---
    if request.GET.get('format') == 'json':
        data = []
        # Limit to recent 50 for performance during frequent polling
        for alert in alerts[:50]:
            data.append({
                'date_detected': alert.date_detected.strftime("%Y-%m-%d %H:%M:%S"),
                'keyword': alert.keyword,
                'message_text': alert.message_text,
                'sender_username': alert.sender_username or 'Unknown',
                'telegram_id': alert.telegram_id or 'Unknown',
                'chat_name': alert.chat_name or 'Private',
                'severity': alert.severity,
                'entities': alert.entities
            })
        return JsonResponse({'alerts': data})
    # -------------------------------------------

    return render(request, 'alerts.html', {
        'alerts': alerts,
        'request': request,
    })


def check_for_alerts(message, sender, chat):
    message_text = message.lower()
    keywords = AlertKeyword.objects.all()

    for keyword in keywords:
        if keyword.word in message_text:
            extracted_entities = [] 
            TelegramAlert.objects.create(
                keyword=keyword.word,
                message_text=message,
                sender_username=sender,
                telegram_id=None,
                chat_name=chat,
                severity=keyword.severity_score,
                entities=extracted_entities
            )

@login_required
def send_test_email(request):
    send_mail(
        subject="✅ Test Email from Django",
        message="Hello! This is a test email from your Django project.",
        from_email="mrmeetjain2004@gmail.com",
        recipient_list=["gorom626@gmail.com"],
        fail_silently=False,
    )
    return HttpResponse("Test email sent successfully!")


@login_required(login_url='login')
def dashboard(request):
    total_alerts = TelegramAlert.objects.count()
    top_keywords = TelegramAlert.objects.values('keyword').annotate(count=Count('id')).order_by('-count')[:5]

    last_7_days = now() - timedelta(days=7)
    alerts_per_day = (
        TelegramAlert.objects
        .filter(date_detected__gte=last_7_days)
        .annotate(day=TruncDate('date_detected'))
        .values('day')
        .annotate(count=Count('id'))
        .order_by('day')
    )

    chart_labels = [data['day'].strftime("%Y-%m-%d") for data in alerts_per_day]
    chart_counts = [data['count'] for data in alerts_per_day]

    # Pie Chart: Alert count by severity
    severity_counts = TelegramAlert.objects.values('severity').annotate(count=Count('id')).order_by('severity')
    severity_labels = [f"Severity {s['severity']}" for s in severity_counts]
    severity_data = [s['count'] for s in severity_counts]

    # Top chat sources
    top_chats = TelegramAlert.objects.values('chat_name').annotate(count=Count('id')).order_by('-count')[:5]

    # Alert Trend (Today - Hourly)
    # We use now().replace(...) to get the start of the current day
    today_start = now().replace(hour=0, minute=0, second=0, microsecond=0)
    
    severity_trend = (
        TelegramAlert.objects
        .filter(date_detected__gte=today_start)
        .annotate(hour=TruncHour('date_detected'))
        .values('hour')
        .annotate(count=Count('id'))
        .order_by('hour')
    )
    
    trend_labels = [item['hour'].strftime('%H:%M') for item in severity_trend]
    trend_counts = [item['count'] for item in severity_trend]

    # --- AJAX Polling Support (Returns JSON) ---
    if request.GET.get('format') == 'json':
        return JsonResponse({
            'total_alerts': total_alerts,
            'top_keywords': list(top_keywords),
            'chart_labels': chart_labels,
            'chart_counts': chart_counts,
            'severity_labels': severity_labels,
            'severity_data': severity_data,
            'top_chats': list(top_chats),
            'trend_labels': trend_labels,
            'trend_counts': trend_counts,
        })
    # -------------------------------------------

    context = {
        'total_alerts': total_alerts,
        'top_keywords': top_keywords,
        'chart_labels': json.dumps(chart_labels),
        'chart_counts': json.dumps(chart_counts),
        'severity_labels': json.dumps(severity_labels),
        'severity_data': json.dumps(severity_data),
        'top_chats': top_chats,
        'trend_labels': json.dumps(trend_labels),
        'trend_counts': json.dumps(trend_counts),
    }

    return render(request, 'dashboard.html', context)

@login_required
def export_alerts_csv(request):
    alerts = TelegramAlert.objects.all()
    
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="alerts.csv"'

    writer = csv.writer(response)
    writer.writerow(['Keyword', 'Message', 'Sender', 'Telegram ID', 'Date', 'Chat'])

    for alert in alerts:
        writer.writerow([
            alert.keyword,
            alert.message_text,
            alert.sender_username,
            alert.telegram_id,
            alert.date_detected,
            alert.chat_name
        ])

    return response

# PDF download
@login_required
def download_pdf_report(request):
    if pisa is None:
        return HttpResponse("Error: xhtml2pdf library not found. Please run 'pip install xhtml2pdf' in your terminal.", status=500)

    alerts = TelegramAlert.objects.all().order_by('-date_detected')[:100]  # Limit for size
    total_alerts = alerts.count()
    top_keywords = TelegramAlert.objects.values('keyword').annotate(count=Count('id')).order_by('-count')[:5]

    context = {
        'alerts': alerts,
        'total_alerts': total_alerts,
        'top_keywords': top_keywords,
    }

    template_path = 'pdf_report.html'
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="alert_report.pdf"'
    
    try:
        template = get_template(template_path)
        html = template.render(context)

        pisa_status = pisa.CreatePDF(html, dest=response)
        if pisa_status.err:
            return HttpResponse('PDF generation error', status=500)
        return response
    except Exception as e:
        return HttpResponse(f'Error generating PDF: {str(e)}', status=500)