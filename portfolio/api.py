"""Small JSON API for managing portfolio projects, protected by a fixed API key.

Auth: send the key in the `X-API-Key` header (or `Authorization: Bearer <key>`).

Endpoints:
    GET    /api/projects/                 list projects
    POST   /api/projects/                 create (JSON body, or multipart with an `image` file)
    GET    /api/projects/<id>/            one project
    PATCH  /api/projects/<id>/            update fields (JSON body); POST works too
    DELETE /api/projects/<id>/            delete
    POST   /api/projects/<id>/image/      upload/replace the screenshot (multipart field `image`)
"""
import hmac
import json
from functools import wraps

from django.conf import settings
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt

from .models import Project

EDITABLE_FIELDS = [
    'title', 'description', 'tech_stack', 'live_link', 'repo_link',
    'display_order', 'is_featured', 'problem', 'solution', 'outcome',
]
BOOL_FIELDS = {'is_featured'}
INT_FIELDS = {'display_order'}


def require_api_key(view):
    @wraps(view)
    def wrapper(request, *args, **kwargs):
        key = request.headers.get('X-API-Key', '')
        auth = request.headers.get('Authorization', '')
        if not key and auth.startswith('Bearer '):
            key = auth[7:].strip()
        expected = getattr(settings, 'PORTFOLIO_API_KEY', '')
        if not expected or not hmac.compare_digest(key.encode(), expected.encode()):
            return JsonResponse({'error': 'Invalid or missing API key'}, status=401)
        return view(request, *args, **kwargs)
    return csrf_exempt(wrapper)


def serialize(project, request):
    data = {f: getattr(project, f) for f in EDITABLE_FIELDS}
    data['id'] = project.id
    data['created_at'] = project.created_at.isoformat() if project.created_at else None
    data['image'] = request.build_absolute_uri(project.image.url) if project.image else None
    return data


def read_payload(request):
    """JSON body, or form fields for multipart requests."""
    if request.content_type == 'application/json':
        try:
            body = json.loads(request.body or b'{}')
        except json.JSONDecodeError:
            raise ValidationError('Body is not valid JSON')
        if not isinstance(body, dict):
            raise ValidationError('Body must be a JSON object')
        return body
    return request.POST.dict()


def coerce(field, value):
    if field in BOOL_FIELDS and isinstance(value, str):
        return value.strip().lower() in ('1', 'true', 'yes', 'on')
    if field in INT_FIELDS:
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ValidationError({field: 'Must be an integer'})
    if field == 'tech_stack' and isinstance(value, list):
        return ', '.join(str(v).strip() for v in value)
    return value


def apply_fields(project, payload):
    unknown = set(payload) - set(EDITABLE_FIELDS)
    if unknown:
        raise ValidationError({'unknown_fields': sorted(unknown)})
    for field, value in payload.items():
        setattr(project, field, coerce(field, value))


def save_project(project, request, image=None):
    if image is not None:
        project.image = image
    project.full_clean(exclude=['image'])
    if project.is_featured:
        # Only one project can be the featured case study.
        Project.objects.filter(is_featured=True).exclude(pk=project.pk).update(is_featured=False)
    project.save()


def error_response(exc):
    detail = exc.message_dict if hasattr(exc, 'error_dict') else exc.messages
    return JsonResponse({'error': detail}, status=400)


@require_api_key
def projects(request):
    if request.method == 'GET':
        qs = Project.objects.all().order_by('display_order', '-created_at', '-id')
        return JsonResponse({'results': [serialize(p, request) for p in qs]})
    if request.method == 'POST':
        project = Project()
        try:
            apply_fields(project, read_payload(request))
            save_project(project, request, request.FILES.get('image'))
        except ValidationError as exc:
            return error_response(exc)
        return JsonResponse(serialize(project, request), status=201)
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@require_api_key
def project_detail(request, pk):
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return JsonResponse({'error': 'Not found'}, status=404)
    if request.method == 'GET':
        return JsonResponse(serialize(project, request))
    if request.method in ('PATCH', 'PUT', 'POST'):
        try:
            apply_fields(project, read_payload(request))
            save_project(project, request, request.FILES.get('image'))
        except ValidationError as exc:
            return error_response(exc)
        return JsonResponse(serialize(project, request))
    if request.method == 'DELETE':
        project.delete()
        return JsonResponse({'deleted': pk})
    return JsonResponse({'error': 'Method not allowed'}, status=405)


@require_api_key
def project_image(request, pk):
    if request.method != 'POST':
        return JsonResponse({'error': 'Method not allowed'}, status=405)
    project = Project.objects.filter(pk=pk).first()
    if project is None:
        return JsonResponse({'error': 'Not found'}, status=404)
    image = request.FILES.get('image')
    if image is None:
        return JsonResponse({'error': 'Send the file in a multipart field named "image"'}, status=400)
    from django.forms import ImageField
    try:
        ImageField().clean(image)
    except ValidationError as exc:
        return error_response(exc)
    image.seek(0)
    old = project.image.name if project.image else None
    project.image = image
    project.save(update_fields=['image'])
    if old and old != project.image.name:
        project.image.storage.delete(old)
    return JsonResponse(serialize(project, request))
