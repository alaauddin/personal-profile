from django.shortcuts import render
from .models import Profile, Highlight, Skill, Project, Experience, Education, Certification


def home(request):
    profile = Profile.objects.first()

    # Skills grouped by category, in the order the categories are declared
    skills = Skill.objects.all()
    skill_groups = []
    for key, label in Skill.CATEGORY_CHOICES:
        items = [s for s in skills if s.category == key]
        if items:
            skill_groups.append({'label': label, 'skills': items})

    projects = list(Project.objects.all().order_by('display_order', '-created_at', '-id'))
    featured = next((p for p in projects if p.is_featured), None)
    if featured:
        projects.remove(featured)

    context = {
        'profile': profile,
        'highlights': Highlight.objects.all(),
        'skills': skills,
        'skill_groups': skill_groups,
        'featured': featured,
        'project_count': len(projects) + (1 if featured else 0),
        'projects': projects,
        'experiences': Experience.objects.all().order_by('-is_current', '-start_date'),
        'educations': Education.objects.all().order_by('-year'),
        'certifications': Certification.objects.all().order_by('-date'),
    }
    return render(request, 'portfolio/home.html', context)
