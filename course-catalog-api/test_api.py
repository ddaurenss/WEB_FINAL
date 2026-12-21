"""Integration tests on a migrated, seeded PostgreSQL database.
Each test rolls back its changes, including commits made by routes.
"""
import unittest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from db import engine, get_db
from main import app
from try_errors import CASES
from models import Enrollment, Student, User
from auth import issue_session

class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.connection = engine.connect()
        self.transaction = self.connection.begin()
        self.session = Session(bind=self.connection, join_transaction_mode="create_savepoint")
        def override():
            yield self.session
        app.dependency_overrides[get_db] = override
        self.client = TestClient(app)
        admin = self.session.query(User).filter_by(email="admin@example.com").one()
        self.headers = {"Authorization": f"Bearer {issue_session(self.session, admin)['access_token']}"}
    def tearDown(self):
        self.client.close()
        app.dependency_overrides.clear()
        self.session.close()
        self.transaction.rollback()
        self.connection.close()
    def test_filters_pagination_and_validation(self):
        cases = {
            "": ["ai-integration", "modern-frontend", "web-security", "backend-fastapi", "semantic-search", "databases-postgresql", "devops-docker", "api-design", "python-testing", "typescript-patterns", "graphql-apis", "accessible-ui"],
            "?level=beginner": ["ai-integration", "api-design", "python-testing", "typescript-patterns", "accessible-ui"],
            "?level=intermediate&is_elective=false&page_size=2&page=2": ["backend-fastapi", "databases-postgresql"],
            "?level=advanced": ["semantic-search", "graphql-apis"],
            "?is_elective=true": ["ai-integration", "api-design", "typescript-patterns", "graphql-apis", "accessible-ui"],
            "?is_elective=false": ["modern-frontend", "web-security", "backend-fastapi", "semantic-search", "databases-postgresql", "devops-docker", "python-testing"],
            "?page_size=2&page=2": ["web-security", "backend-fastapi"],
            "?page_size=2&page=4": ["devops-docker", "api-design"],
        }
        for query, expected in cases.items():
            with self.subTest(query=query):
                r = self.client.get('/courses' + query)
                self.assertEqual(r.status_code, 200)
                self.assertEqual([row['id'] for row in r.json()], expected)
        for query in ('?page=0','?sort=nope','?level=expert','?page_size=101'):
            self.assertEqual(self.client.get('/courses'+query).status_code,422)
        rows=self.client.get('/courses?sort=title').json()
        self.assertEqual([r['title'] for r in rows],sorted(r['title'] for r in rows))
    def test_error_contract_and_session_recovery(self):
        for title, path, body, status, _slug in CASES:
            with self.subTest(title=title):
                if title == "already enrolled":
                    existing = self.session.query(Enrollment).join(Student).filter(
                        Student.email == "aigerim@example.com"
                    ).one()
                    body = {"courseId": existing.course_id, "studentId": existing.student_id}
                self.assertEqual(self.client.post(path,json=body,headers=self.headers).status_code,status)
        self.assertEqual(self.client.get('/courses').status_code,200)
    def test_create_student_rejects_blank_name_in_rest_and_graphql(self):
        rest = self.client.post('/students', json={'name': '  ', 'email': 'sp@example.com'}, headers=self.headers)
        self.assertEqual(rest.status_code, 422)
        self.assertEqual(rest.headers['content-type'], 'application/problem+json')
        # StudentIn's minimum length check runs before the service-layer validator.
        self.assertTrue(rest.json()['type'].endswith('/validation-error'))

        graphql = self.client.post('/graphql', json={'query': '''
            mutation {
              createStudent(input: {name: "  ", email: "sp@example.com"}) {
                student { id }
                userErrors { code message }
              }
            }
        '''}, headers=self.headers)
        result = graphql.json()['data']['createStudent']
        self.assertIsNone(result['student'])
        self.assertEqual(result['userErrors'][0]['code'], 'INVALID_NAME')
    def test_student_enrollment_join_and_stats(self):
        r=self.client.post('/students',json={'name':'New Student','email':'new@example.com'},headers=self.headers)
        self.assertEqual(r.status_code,201)
        sid=r.json()['id']
        body={'courseId':'web-security','studentId':sid}
        r=self.client.post('/enrollments',json=body,headers=self.headers)
        self.assertEqual(r.status_code,201)
        self.assertIn('enrolledAt',r.json())
        rows=self.client.get('/enrollments',headers=self.headers).json()
        self.assertEqual(rows[-1]['studentName'],'New Student')
        stats=self.client.get('/stats/courses',headers=self.headers).json()
        self.assertEqual(sum(r['enrolled'] for r in stats),len(rows))
        self.assertEqual(next(r['enrolled'] for r in stats if r['courseId']=='api-design'),0)
    def test_like_and_missing(self):
        before=self.client.get('/courses/api-design').json()['likes']
        first=self.client.post('/courses/api-design/like',headers=self.headers)
        second=self.client.post('/courses/api-design/like',headers=self.headers)
        self.assertEqual(first.status_code,200)
        self.assertEqual(second.status_code,200)
        self.assertEqual(first.json()['likes'],before+1)
        self.assertEqual(second.json()['likes'],before+1)
        self.assertTrue(self.client.get('/courses/api-design/like',headers=self.headers).json()['liked'])
        removed=self.client.delete('/courses/api-design/like',headers=self.headers)
        self.assertEqual(removed.status_code,200)
        self.assertEqual(removed.json()['likes'],before)
        for path in ('/courses/nope','/courses/nope/like'):
            r=self.client.post(path,headers=self.headers) if path.endswith('like') else self.client.get(path)
            self.assertEqual(r.status_code,404)
    def test_docs_cors_and_contract(self):
        self.assertEqual(self.client.get('/docs').status_code,200)
        schema=self.client.get('/openapi.json').json()
        self.assertIn('/stats/courses',schema['paths'])
        r=self.client.options('/enrollments',headers={'Origin':'http://localhost:3000','Access-Control-Request-Method':'POST','Access-Control-Request-Headers':'content-type'})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.headers['access-control-allow-origin'],'http://localhost:3000')
        self.assertEqual(self.client.post('/enrollments',json={'courseId':'api-design','studentName':'Old contract'},headers=self.headers).status_code,422)

if __name__ == '__main__':
    unittest.main()
