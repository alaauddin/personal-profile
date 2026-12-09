from django.contrib import admin
from .models import Profile, Highlight, Skill, Project, Experience, Education, Certification


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'location', 'availability')
    fieldsets = (
        (None, {'fields': ('name', 'bio', 'profile_image', 'resume')}),
        ('Shown in the hero', {'fields': ('availability', 'location')}),
        ('Contact & links', {'fields': ('email', 'phone_number', 'github_link', 'linkedin_link')}),
    )


@admin.register(Highlight)
class HighlightAdmin(admin.ModelAdmin):
    list_display = ('value', 'label', 'display_order')
    list_editable = ('display_order',)


@admin.register(Skill)
class SkillAdmin(admin.ModelAdmin):
    list_display = ('name', 'category')
    list_editable = ('category',)
    list_filter = ('category',)


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ('title', 'is_featured', 'display_order', 'created_at')
    list_editable = ('is_featured', 'display_order')
    fieldsets = (
        (None, {'fields': ('title', 'description', 'image', 'tech_stack', 'live_link', 'repo_link', 'display_order')}),
        ('Case study (shown when "featured" is ticked)', {
            'fields': ('is_featured', 'problem', 'solution', 'outcome'),
        }),
    )


@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ('role', 'company', 'start_date', 'end_date', 'is_current')


@admin.register(Education)
class EducationAdmin(admin.ModelAdmin):
    list_display = ('degree', 'institution', 'year')


@admin.register(Certification)
class CertificationAdmin(admin.ModelAdmin):
    list_display = ('name', 'issuer', 'date')
