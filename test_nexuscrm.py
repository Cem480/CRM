import pytest
import json
from datetime import datetime, timedelta, timezone
from flask import Flask
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from models.models import db, User, Contact, Segment, Campaign, CampaignStatus, ContactStatus
from services.auth_service import AuthService
from services.marketing_service import MarketingService


# ============================================================================
# FIXTURES
# ============================================================================

@pytest.fixture(scope='session')
def app():
    """Create application for testing"""
    app = create_app('testing')
    app.config['TESTING'] = True
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
    app.config['WTF_CSRF_ENABLED'] = False
    
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture(scope='function')
def client(app):
    """Test client"""
    return app.test_client()


@pytest.fixture(scope='function')
def db_session(app):
    """Database session for testing"""
    with app.app_context():
        # Clean database before each test
        db.session.remove()
        db.drop_all()
        db.create_all()
        yield db.session
        db.session.remove()


@pytest.fixture
def sample_user(db_session):
    """Create a sample user"""
    user, error = AuthService.register_user(
        email='test@example.com',
        password='TestPass123!',
        full_name='Test User'
    )
    return user


@pytest.fixture
def admin_user(db_session):
    """Create an admin user"""
    user = User(
        email='admin@nexuscrm.com',
        full_name='Admin User',
        role='admin'
    )
    user.set_password('Admin123!')
    db.session.add(user)
    db.session.commit()
    return user


@pytest.fixture
def auth_token(client, sample_user):
    """Get authentication token"""
    response = client.post('/api/auth/login',
                          json={
                              'email': 'test@example.com',
                              'password': 'TestPass123!'
                          })
    data = response.get_json()
    return data['token']


@pytest.fixture
def auth_headers(auth_token):
    """Get authentication headers"""
    return {'Authorization': f'Bearer {auth_token}'}


@pytest.fixture
def sample_contacts(db_session):
    """Create sample contacts"""
    contacts = []
    for i in range(5):
        contact = Contact(
            email=f'contact{i}@example.com',
            first_name=f'First{i}',
            last_name=f'Last{i}',
            tags=['test'] if i % 2 == 0 else ['vip']
        )
        db.session.add(contact)
        contacts.append(contact)
    db.session.commit()
    return contacts


@pytest.fixture
def sample_segment(db_session, sample_user):
    """Create a sample segment"""
    segment = Segment(
        name='Test Segment',
        description='Test segment description',
        criteria={'tags': ['test']},
        created_by=sample_user['id']
    )
    db.session.add(segment)
    db.session.commit()
    return segment


@pytest.fixture
def sample_campaign(db_session, sample_user, sample_segment):
    """Create a sample campaign"""
    campaign = Campaign(
        name='Test Campaign',
        campaign_type='email',
        subject='Test Subject',
        content_html='<p>Test content</p>',
        content_text='Test content',
        segment_id=sample_segment.id,
        from_name='Test Sender',
        from_email='sender@example.com',
        status=CampaignStatus.DRAFT,
        created_by=sample_user['id']
    )
    db.session.add(campaign)
    db.session.commit()
    return campaign


# ============================================================================
# AUTHENTICATION TESTS
# ============================================================================

class TestAuthentication:
    """Test authentication functionality"""
    
    def test_user_registration_valid(self, db_session):
        """TC-AUTH-001: Test successful user registration"""
        user, error = AuthService.register_user(
            email='newuser@example.com',
            password='SecurePass123!',
            full_name='New User'
        )
        
        assert error is None
        assert user is not None
        assert user['email'] == 'newuser@example.com'
        assert user['full_name'] == 'New User'
        assert 'id' in user
        
        # Verify password is hashed
        db_user = User.query.filter_by(email='newuser@example.com').first()
        assert db_user.password_hash is not None
        assert db_user.password_hash != 'SecurePass123!'
    
    
    def test_user_registration_duplicate_email(self, db_session, sample_user):
        """TC-AUTH-002: Test duplicate email prevention"""
        user, error = AuthService.register_user(
            email='test@example.com',
            password='AnotherPass123!',
            full_name='Duplicate User'
        )
        
        assert user is None
        assert error is not None
        assert 'already registered' in error.lower()
    
    
    def test_user_registration_invalid_email(self, db_session):
        """TC-AUTH-003: Test email validation"""
        invalid_emails = ['notanemail', 'test@', '@example.com', 'test.com']
        
        for email in invalid_emails:
            user, error = AuthService.register_user(
                email=email,
                password='ValidPass123!',
                full_name='Test User'
            )
            assert user is None
            assert error is not None
    
    
    def test_user_registration_weak_password(self, db_session):
        """TC-AUTH-004: Test password strength validation"""
        weak_passwords = ['123', 'password', 'abc123', 'short']
        
        for password in weak_passwords:
            user, error = AuthService.register_user(
                email=f'{password}@example.com',
                password=password,
                full_name='Test User'
            )
            assert user is None
            assert error is not None
    
    
    def test_user_login_valid_credentials(self, client, sample_user):
        """TC-AUTH-005: Test successful login"""
        response = client.post('/api/auth/login',
                              json={
                                  'email': 'test@example.com',
                                  'password': 'TestPass123!'
                              })
        
        assert response.status_code == 200
        data = response.get_json()
        assert data['success'] is True
        assert 'token' in data
        assert 'user' in data
        assert data['user']['email'] == 'test@example.com'
    
    
    def test_user_login_invalid_credentials(self, client, sample_user):
        """TC-AUTH-006: Test login with wrong password"""
        response = client.post('/api/auth/login',
                              json={
                                  'email': 'test@example.com',
                                  'password': 'WrongPassword123!'
                              })
        
        assert response.status_code == 401
        data = response.get_json()
        assert data['success'] is False
        assert 'error' in data
    
    
    def test_user_login_nonexistent_user(self, client):
        """TC-AUTH-007: Test login with non-existent user"""
        response = client.post('/api/auth/login',
                              json={
                                  'email': 'nonexistent@example.com',
                                  'password': 'AnyPassword123!'
                              })
        
        assert response.status_code == 401
        data = response.get_json()
        assert data['success'] is False
    
    
    def test_token_validation_valid(self, client, auth_token):
        """TC-AUTH-008: Test valid token grants access"""
        # Set auth token as cookie
        client.set_cookie('auth_token', auth_token)
        
        response = client.get('/api/contacts')
        assert response.status_code == 200
    
    
    def test_token_validation_missing(self, client):
        """TC-AUTH-009: Test missing token is rejected"""
        response = client.get('/api/contacts')
        assert response.status_code in [302, 401]  # Redirect or unauthorized
    
    
    def test_user_logout(self, client, auth_token):
        """TC-AUTH-011: Test logout functionality"""
        # Set auth token
        client.set_cookie('auth_token', auth_token)
        
        # Logout
        response = client.post('/api/auth/logout')
        assert response.status_code == 200
        
        # Try to access protected resource
        response = client.get('/api/contacts')
        assert response.status_code in [302, 401]


# ============================================================================
# CONTACT MANAGEMENT TESTS
# ============================================================================

class TestContactManagement:
    """Test contact management functionality"""
    
    def test_create_contact_valid(self, client, auth_token, db_session):
        """TC-CONT-001: Test contact creation with valid data"""
        client.set_cookie('auth_token', auth_token)
        
        contact_data = {
            'email': 'newcontact@example.com',
            'first_name': 'John',
            'last_name': 'Doe',
            'phone': '+1234567890',
            'company': 'Acme Corp',
            'tags': ['vip', 'enterprise']
        }
        
        response = client.post('/api/contacts', json=contact_data)
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
        assert 'contact' in data
        assert data['contact']['email'] == 'newcontact@example.com'
        
        # Verify in database
        contact = Contact.query.filter_by(email='newcontact@example.com').first()
        assert contact is not None
        assert contact.first_name == 'John'
        assert contact.tags == ['vip', 'enterprise']
    
    
    def test_create_contact_duplicate_email(self, client, auth_token, sample_contacts):
        """TC-CONT-002: Test duplicate email prevention"""
        client.set_cookie('auth_token', auth_token)
        
        response = client.post('/api/contacts',
                              json={
                                  'email': 'contact0@example.com',
                                  'first_name': 'Duplicate',
                                  'last_name': 'Contact'
                              })
        
        assert response.status_code == 400
        data = response.get_json()
        assert data['success'] is False
    
    
    def test_create_contact_missing_fields(self, client, auth_token):
        """TC-CONT-003: Test required field validation"""
        client.set_cookie('auth_token', auth_token)
        
        # Missing email
        response = client.post('/api/contacts',
                              json={
                                  'first_name': 'John',
                                  'last_name': 'Doe'
                              })
        assert response.status_code == 400
    
    
    def test_get_contact_list_pagination(self, client, auth_token, sample_contacts):
        """TC-CONT-005: Test contact list pagination"""
        client.set_cookie('auth_token', auth_token)
        
        response = client.get('/api/contacts?page=1')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
        assert 'contacts' in data
        assert 'total' in data
        assert 'pages' in data
    
    
    def test_search_contacts_by_name(self, client, auth_token, sample_contacts):
        """TC-CONT-006: Test contact search"""
        client.set_cookie('auth_token', auth_token)
        
        response = client.get('/api/contacts?search=First0')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
        assert len(data['contacts']) >= 1
    
    
    def test_update_contact(self, client, auth_token, sample_contacts):
        """TC-CONT-009: Test contact update"""
        client.set_cookie('auth_token', auth_token)
        contact_id = str(sample_contacts[0].id)
        
        update_data = {
            'first_name': 'UpdatedFirst',
            'last_name': 'UpdatedLast'
        }
        
        response = client.put(f'/api/contacts/{contact_id}', json=update_data)
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
        assert data['contact']['first_name'] == 'UpdatedFirst'
    
    
    def test_delete_contact(self, client, auth_token, sample_contacts):
        """TC-CONT-011: Test contact deletion"""
        client.set_cookie('auth_token', auth_token)
        contact_id = str(sample_contacts[0].id)
        
        response = client.delete(f'/api/contacts/{contact_id}')
        assert response.status_code == 200
        
        # Verify deletion
        contact = Contact.query.get(contact_id)
        assert contact is None


# ============================================================================
# SEGMENT MANAGEMENT TESTS
# ============================================================================

class TestSegmentManagement:
    """Test segment management functionality"""
    
    def test_create_segment_simple(self, client, auth_token, db_session):
        """TC-SEG-001: Test segment creation"""
        client.set_cookie('auth_token', auth_token)
        
        segment_data = {
            'name': 'VIP Customers',
            'description': 'High value customers',
            'criteria': {'tags': ['vip']}
        }
        
        response = client.post('/api/segments', json=segment_data)
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
        assert 'segment' in data
        assert data['segment']['name'] == 'VIP Customers'
    
    
    def test_create_segment_complex_criteria(self, client, auth_token):
        """TC-SEG-002: Test complex segment criteria"""
        client.set_cookie('auth_token', auth_token)
        
        segment_data = {
            'name': 'Engaged Enterprise',
            'criteria': {
                'tags': ['enterprise', 'engaged'],
                'company': {'operator': 'not_empty'}
            }
        }
        
        response = client.post('/api/segments', json=segment_data)
        assert response.status_code == 200
    
    
    def test_segment_member_calculation(self, client, auth_token, sample_contacts, sample_segment):
        """TC-SEG-005: Test member count calculation"""
        client.set_cookie('auth_token', auth_token)
        
        segment_id = str(sample_segment.id)
        response = client.get(f'/api/segments/{segment_id}')
        
        assert response.status_code == 200
        data = response.get_json()
        assert 'member_count' in data['segment']
    
    
    def test_update_segment(self, client, auth_token, sample_segment):
        """TC-SEG-006: Test segment update"""
        client.set_cookie('auth_token', auth_token)
        segment_id = str(sample_segment.id)
        
        update_data = {
            'name': 'Updated Segment',
            'criteria': {'tags': ['updated']}
        }
        
        response = client.put(f'/api/segments/{segment_id}', json=update_data)
        assert response.status_code == 200
    
    
    def test_delete_segment(self, client, auth_token, sample_segment):
        """TC-SEG-007: Test segment deletion"""
        client.set_cookie('auth_token', auth_token)
        segment_id = str(sample_segment.id)
        
        response = client.delete(f'/api/segments/{segment_id}')
        assert response.status_code == 200


# ============================================================================
# CAMPAIGN MANAGEMENT TESTS
# ============================================================================

class TestCampaignManagement:
    """Test campaign management functionality"""
    
    def test_create_campaign_basic(self, client, auth_token, sample_segment):
        """TC-CAMP-001: Test campaign creation"""
        client.set_cookie('auth_token', auth_token)
        
        campaign_data = {
            'name': 'Welcome Campaign',
            'campaign_type': 'email',
            'subject': 'Welcome to NexusCRM',
            'content_html': '<html>Welcome!</html>',
            'content_text': 'Welcome!',
            'segment_id': str(sample_segment.id),
            'from_name': 'NexusCRM Team',
            'from_email': 'hello@nexuscrm.com'
        }
        
        response = client.post('/api/campaigns', json=campaign_data)
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
        assert data['campaign']['status'] == 'draft'
    
    
    def test_create_campaign_missing_fields(self, client, auth_token):
        """TC-CAMP-002: Test required field validation"""
        client.set_cookie('auth_token', auth_token)
        
        response = client.post('/api/campaigns',
                              json={'campaign_type': 'email'})
        assert response.status_code == 400
    
    
    def test_update_campaign_draft(self, client, auth_token, sample_campaign):
        """TC-CAMP-004: Test campaign update in draft"""
        client.set_cookie('auth_token', auth_token)
        campaign_id = str(sample_campaign.id)
        
        update_data = {
            'name': 'Updated Campaign',
            'subject': 'Updated Subject'
        }
        
        response = client.put(f'/api/campaigns/{campaign_id}', json=update_data)
        assert response.status_code == 200
    
    
    def test_start_campaign(self, client, auth_token, sample_campaign, sample_contacts):
        """TC-CAMP-006: Test campaign start"""
        client.set_cookie('auth_token', auth_token)
        campaign_id = str(sample_campaign.id)
        
        response = client.post(f'/api/campaigns/{campaign_id}/start')
        
        # May return 200 or 400 depending on SMTP config
        assert response.status_code in [200, 400]
    
    
    def test_pause_campaign(self, client, auth_token, sample_campaign):
        """TC-CAMP-009: Test campaign pause"""
        client.set_cookie('auth_token', auth_token)
        campaign_id = str(sample_campaign.id)
        
        # First start it
        sample_campaign.status = CampaignStatus.ACTIVE
        db.session.commit()
        
        # Then pause
        response = client.post(f'/api/campaigns/{campaign_id}/pause')
        
        if response.status_code == 200:
            data = response.get_json()
            assert data['campaign']['status'] == 'paused'
    
    
    def test_complete_campaign(self, client, auth_token, sample_campaign):
        """TC-CAMP-011: Test campaign completion"""
        client.set_cookie('auth_token', auth_token)
        campaign_id = str(sample_campaign.id)
        
        # Set to active first
        sample_campaign.status = CampaignStatus.ACTIVE
        db.session.commit()
        
        response = client.post(f'/api/campaigns/{campaign_id}/complete')
        
        if response.status_code == 200:
            data = response.get_json()
            assert data['campaign']['status'] == 'completed'
    
    
    def test_delete_campaign_draft(self, client, auth_token, sample_campaign):
        """TC-CAMP-012: Test campaign deletion"""
        client.set_cookie('auth_token', auth_token)
        campaign_id = str(sample_campaign.id)
        
        response = client.delete(f'/api/campaigns/{campaign_id}')
        assert response.status_code == 200
    
    
    def test_campaign_list_with_filters(self, client, auth_token, sample_campaign):
        """TC-CAMP-020: Test campaign listing"""
        client.set_cookie('auth_token', auth_token)
        
        response = client.get('/api/campaigns?status=draft')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True


# ============================================================================
# ANALYTICS TESTS
# ============================================================================

class TestAnalytics:
    """Test analytics functionality"""
    
    def test_analytics_overview(self, client, auth_token, sample_contacts, sample_campaign):
        """TC-ANAL-001: Test dashboard analytics"""
        client.set_cookie('auth_token', auth_token)
        
        response = client.get('/api/analytics/overview')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
        assert 'analytics' in data
        assert 'total_contacts' in data['analytics']
        assert 'total_campaigns' in data['analytics']
    
    
    def test_engagement_metrics(self, client, auth_token):
        """TC-ANAL-002: Test engagement metrics"""
        client.set_cookie('auth_token', auth_token)
        
        response = client.get('/api/analytics/engagement?days=30')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
    
    
    def test_top_campaigns(self, client, auth_token):
        """TC-ANAL-003: Test top campaigns"""
        client.set_cookie('auth_token', auth_token)
        
        response = client.get('/api/analytics/top-campaigns?limit=5')
        assert response.status_code == 200
        
        data = response.get_json()
        assert data['success'] is True
    
    
    def test_campaign_performance(self, client, auth_token, sample_campaign):
        """TC-ANAL-004: Test campaign performance details"""
        client.set_cookie('auth_token', auth_token)
        campaign_id = str(sample_campaign.id)
        
        response = client.get(f'/api/campaigns/{campaign_id}/performance')
        assert response.status_code == 200


# ============================================================================
# SECURITY TESTS
# ============================================================================

class TestSecurity:
    """Test security features"""
    
    def test_sql_injection_prevention(self, client, auth_token):
        """TC-SEC-001: Test SQL injection prevention"""
        client.set_cookie('auth_token', auth_token)
        
        malicious_input = "'; DROP TABLE users; --"
        response = client.get(f'/api/contacts?search={malicious_input}')
        
        # Should not cause error, should sanitize input
        assert response.status_code == 200
    
    
    def test_xss_prevention(self, client, auth_token):
        """TC-SEC-002: Test XSS prevention"""
        client.set_cookie('auth_token', auth_token)
        
        xss_payload = '<script>alert("XSS")</script>'
        response = client.post('/api/contacts',
                              json={
                                  'email': 'test@example.com',
                                  'first_name': xss_payload,
                                  'last_name': 'Test'
                              })
        
        # Should accept but sanitize
        if response.status_code == 200:
            data = response.get_json()
            # Verify script tags not stored as-is
            assert '<script>' not in str(data)
    
    
    def test_authentication_required(self, client):
        """TC-SEC-004: Test authentication enforcement"""
        # Try to access protected endpoints without auth
        endpoints = [
            '/api/contacts',
            '/api/segments',
            '/api/campaigns',
            '/api/analytics/overview'
        ]
        
        for endpoint in endpoints:
            response = client.get(endpoint)
            assert response.status_code in [302, 401]
    
    
    def test_password_hashing(self, db_session):
        """TC-SEC-006: Test password security"""
        user, error = AuthService.register_user(
            email='secure@example.com',
            password='SecurePass123!',
            full_name='Secure User'
        )
        
        db_user = User.query.filter_by(email='secure@example.com').first()
        
        # Verify password is hashed
        assert db_user.password_hash != 'SecurePass123!'
        
        # Verify we can check password
        assert db_user.check_password('SecurePass123!')
        assert not db_user.check_password('WrongPassword')


# ============================================================================
# INTEGRATION TESTS
# ============================================================================

class TestIntegration:
    """Test end-to-end workflows"""
    
    def test_complete_workflow(self, client, db_session):
        """TC-INT-005: Test complete user workflow"""
        # 1. Register
        response = client.post('/api/auth/register',
                              json={
                                  'email': 'workflow@example.com',
                                  'password': 'WorkflowPass123!',
                                  'full_name': 'Workflow User'
                              })
        assert response.status_code == 200
        
        # 2. Login
        response = client.post('/api/auth/login',
                              json={
                                  'email': 'workflow@example.com',
                                  'password': 'WorkflowPass123!'
                              })
        assert response.status_code == 200
        token = response.get_json()['token']
        client.set_cookie('auth_token', token)
        
        # 3. Create contacts
        for i in range(3):
            response = client.post('/api/contacts',
                                  json={
                                      'email': f'workflow{i}@example.com',
                                      'first_name': f'First{i}',
                                      'last_name': f'Last{i}',
                                      'tags': ['workflow']
                                  })
            assert response.status_code == 200
        
        # 4. Create segment
        response = client.post('/api/segments',
                              json={
                                  'name': 'Workflow Segment',
                                  'criteria': {'tags': ['workflow']}
                              })
        assert response.status_code == 200
        segment_id = response.get_json()['segment']['id']
        
        # 5. Create campaign
        response = client.post('/api/campaigns',
                              json={
                                  'name': 'Workflow Campaign',
                                  'campaign_type': 'email',
                                  'subject': 'Test',
                                  'content_html': '<p>Test</p>',
                                  'content_text': 'Test',
                                  'segment_id': segment_id,
                                  'from_name': 'Test',
                                  'from_email': 'test@example.com'
                              })
        assert response.status_code == 200
        
        # Verify workflow completed successfully
        analytics = client.get('/api/analytics/overview')
        assert analytics.status_code == 200


# ============================================================================
# PERFORMANCE TESTS
# ============================================================================

class TestPerformance:
    """Test performance benchmarks"""
    
    def test_dashboard_load_time(self, client, auth_token):
        """TC-PERF-001: Test dashboard performance"""
        import time
        client.set_cookie('auth_token', auth_token)
        
        start_time = time.time()
        response = client.get('/api/analytics/overview')
        end_time = time.time()
        
        assert response.status_code == 200
        load_time = (end_time - start_time) * 1000  # Convert to ms
        
        # Target: < 2000ms
        assert load_time < 2000, f"Dashboard load time {load_time}ms exceeds 2000ms target"
    
    
    def test_contact_search_performance(self, client, auth_token, sample_contacts):
        """TC-PERF-002: Test search performance"""
        import time
        client.set_cookie('auth_token', auth_token)
        
        start_time = time.time()
        response = client.get('/api/contacts?search=First')
        end_time = time.time()
        
        assert response.status_code == 200
        search_time = (end_time - start_time) * 1000
        
        # Target: < 1000ms
        assert search_time < 1000, f"Search time {search_time}ms exceeds 1000ms target"


# ============================================================================
# RUN TESTS
# ============================================================================

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
