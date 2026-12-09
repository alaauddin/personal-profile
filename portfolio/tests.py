from django.test import TestCase
from django.urls import reverse
from datetime import date
from .models import Profile, Experience

class ExperienceOrderingTest(TestCase):
    def setUp(self):
        # Create a basic profile since the home view retrieves it
        self.profile = Profile.objects.create(
            name="Test User",
            bio="Test Bio",
            email="test@example.com"
        )
        
        # Create some experience objects with varying start dates and current status
        # Exp 1: Old current job, started 2020
        self.exp1 = Experience.objects.create(
            role="Old Current Developer",
            company="Company A",
            start_date=date(2020, 1, 1),
            is_current=True,
            description="Did some dev work"
        )
        
        # Exp 2: Newer past job, started 2021
        self.exp2 = Experience.objects.create(
            role="Newer Past Developer",
            company="Company B",
            start_date=date(2021, 2, 1),
            end_date=date(2022, 1, 1),
            is_current=False,
            description="Currently devving"
        )
        
        # Exp 3: Old past job, started 2018
        self.exp3 = Experience.objects.create(
            role="Junior Developer",
            company="Company C",
            start_date=date(2018, 1, 1),
            end_date=date(2019, 12, 31),
            is_current=False,
            description="Began devving"
        )
        
        # Exp 4: Newest current job, started 2022
        self.exp4 = Experience.objects.create(
            role="Newest Current Developer",
            company="Company D",
            start_date=date(2022, 1, 1),
            is_current=True,
            description="Currently leading"
        )

    def test_experience_ordering(self):
        """
        Verify that experiences are ordered such that 'is_current=True' (Present)
        is placed first, ordered by start_date descending, followed by non-current
        experiences ordered by start_date descending.
        """
        response = self.client.get(reverse('home'))
        self.assertEqual(response.status_code, 200)
        
        experiences = list(response.context['experiences'])
        
        # Expected order:
        # 1. exp4 (is_current=True, start_date=2022-01-01)
        # 2. exp1 (is_current=True, start_date=2020-01-01)
        # 3. exp2 (is_current=False, start_date=2021-02-01)
        # 4. exp3 (is_current=False, start_date=2018-01-01)
        expected_order = [self.exp4, self.exp1, self.exp2, self.exp3]
        
        self.assertEqual(experiences, expected_order)


import io
import shutil
import tempfile

from django.test import TestCase, override_settings
from PIL import Image

from .models import Project

KEY = 'test-key'
MEDIA = tempfile.mkdtemp()


def png_file(name='shot.png'):
    buf = io.BytesIO()
    Image.new('RGB', (10, 10), 'red').save(buf, 'PNG')
    buf.seek(0)
    buf.name = name
    return buf


@override_settings(PORTFOLIO_API_KEY=KEY, MEDIA_ROOT=MEDIA)
class ProjectApiTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def auth(self):
        return {'HTTP_X_API_KEY': KEY}

    def test_rejects_missing_or_wrong_key(self):
        self.assertEqual(self.client.get('/api/projects/').status_code, 401)
        self.assertEqual(self.client.get('/api/projects/', HTTP_X_API_KEY='nope').status_code, 401)

    def test_bearer_header_works(self):
        r = self.client.get('/api/projects/', HTTP_AUTHORIZATION=f'Bearer {KEY}')
        self.assertEqual(r.status_code, 200)

    def test_create_update_upload_delete(self):
        r = self.client.post('/api/projects/', {'title': 'ERP', 'description': 'd', 'tech_stack': ['Django', 'JS']},
                             content_type='application/json', **self.auth())
        self.assertEqual(r.status_code, 201, r.content)
        pk = r.json()['id']
        self.assertEqual(r.json()['tech_stack'], 'Django, JS')

        r = self.client.patch(f'/api/projects/{pk}/', {'live_link': 'https://example.com', 'is_featured': True},
                              content_type='application/json', **self.auth())
        self.assertEqual(r.status_code, 200, r.content)
        self.assertTrue(Project.objects.get(pk=pk).is_featured)

        r = self.client.post(f'/api/projects/{pk}/image/', {'image': png_file()}, **self.auth())
        self.assertEqual(r.status_code, 200, r.content)
        self.assertIn('/media/projects/', r.json()['image'])

        self.assertEqual(self.client.delete(f'/api/projects/{pk}/', **self.auth()).status_code, 200)
        self.assertFalse(Project.objects.filter(pk=pk).exists())

    def test_multipart_create_with_image(self):
        r = self.client.post('/api/projects/', {'title': 'T', 'description': 'd', 'tech_stack': 'Py',
                                                'image': png_file()}, **self.auth())
        self.assertEqual(r.status_code, 201, r.content)
        self.assertIsNotNone(r.json()['image'])

    def test_validation_errors(self):
        r = self.client.post('/api/projects/', {'title': 'x', 'bogus': 1}, content_type='application/json', **self.auth())
        self.assertEqual(r.status_code, 400)
        r = self.client.post('/api/projects/', {'description': 'no title'}, content_type='application/json', **self.auth())
        self.assertEqual(r.status_code, 400)
        p = Project.objects.create(title='a', description='b', tech_stack='c')
        r = self.client.post(f'/api/projects/{p.pk}/image/', {'image': io.BytesIO(b'not an image')}, **self.auth())
        self.assertEqual(r.status_code, 400)

    def test_only_one_featured(self):
        a = Project.objects.create(title='a', description='b', tech_stack='c', is_featured=True)
        b = Project.objects.create(title='b', description='b', tech_stack='c')
        self.client.patch(f'/api/projects/{b.pk}/', {'is_featured': True}, content_type='application/json', **self.auth())
        a.refresh_from_db()
        self.assertFalse(a.is_featured)
