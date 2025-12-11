
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash, make_response
from functools import wraps
from datetime import datetime
import os
from dotenv import load_dotenv
load_dotenv()
# Import configuration
from config.config import get_config

# Import models
from models.models import db, User, Session, Contact, Segment, Campaign, CampaignStatus

# Import services
from services.auth_service import AuthService
from services.marketing_service import MarketingService, mail


def create_app(config_name=None):
    """Application factory pattern"""
    app = Flask(__name__)
    
    # Load configuration
    config = get_config(config_name)
    app.config.from_object(config)
    
    # Initialize extensions
    db.init_app(app)
    mail.init_app(app)
    
    # Register blueprints/routes
    register_routes(app)
    
    # Create tables
    with app.app_context():
        db.create_all()
    
    return app


# ============================================================================
# DECORATORS
# ============================================================================

def login_required(f):
    """Decorator to require authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.cookies.get('auth_token')
        if not token:
            if request.is_json:
                return jsonify({'success': False, 'error': 'Authentication required'}), 401
            return redirect(url_for('login'))
        
        user, session, error = AuthService.validate_token(token)
        if error:
            if request.is_json:
                return jsonify({'success': False, 'error': error}), 401
            response = redirect(url_for('login'))
            response.delete_cookie('auth_token')
            return response
        
        # Add user to request context
        request.current_user = user
        request.current_session = session
        return f(*args, **kwargs)
    return decorated_function


def get_current_user():
    """Get current user from request context"""
    return getattr(request, 'current_user', None)


# ============================================================================
# ROUTES
# ============================================================================

def register_routes(app):
    """Register all application routes"""
    
    # PAGE ROUTES
    @app.route('/')
    def index():
        """Landing page"""
        token = request.cookies.get('auth_token')
        if token:
            user, _, error = AuthService.validate_token(token)
            if not error:
                return redirect(url_for('dashboard'))
        return render_template('index.html')
    
    @app.route('/login')
    def login():
        """Login page"""
        token = request.cookies.get('auth_token')
        if token:
            user, _, error = AuthService.validate_token(token)
            if not error:
                return redirect(url_for('dashboard'))
        return render_template('login.html')
    
    @app.route('/register')
    def register():
        """Registration page"""
        return render_template('register.html')
    
    @app.route('/dashboard')
    @login_required
    def dashboard():
        """Main dashboard"""
        user = get_current_user()
        analytics = MarketingService.get_analytics_overview()
        recent_campaigns = Campaign.query.order_by(Campaign.created_at.desc()).limit(5).all()
        
        return render_template('dashboard.html', 
                             user=user, 
                             analytics=analytics,
                             recent_campaigns=[c.to_dict() for c in recent_campaigns])
    
    @app.route('/contacts')
    @login_required
    def contacts_page():
        """Contacts management page"""
        user = get_current_user()
        page = request.args.get('page', 1, type=int)
        search = request.args.get('search', '')
        
        contacts_data = MarketingService.get_contacts(page=page, search=search)
        segments = Segment.query.all()
        
        return render_template('contacts.html', 
                             user=user, 
                             contacts_data=contacts_data,
                             segments=[s.to_dict() for s in segments],
                             search=search)
    
    @app.route('/segments')
    @login_required
    def segments_page():
        """Segments management page"""
        user = get_current_user()
        page = request.args.get('page', 1, type=int)
        
        segments_data = MarketingService.get_segments(page=page)
        
        return render_template('segments.html', 
                             user=user, 
                             segments_data=segments_data)
    
    @app.route('/campaigns')
    @login_required
    def campaigns_page():
        """Campaigns management page"""
        user = get_current_user()
        page = request.args.get('page', 1, type=int)
        status = request.args.get('status', '')
        
        campaigns_data = MarketingService.get_campaigns(page=page, status=status if status else None)
        segments = Segment.query.all()
        
        return render_template('campaigns.html', 
                             user=user, 
                             campaigns_data=campaigns_data,
                             segments=[s.to_dict() for s in segments],
                             current_status=status)
    
    @app.route('/campaigns/<campaign_id>')
    @login_required
    def campaign_detail(campaign_id):
        """Campaign detail page"""
        user = get_current_user()
        campaign = MarketingService.get_campaign(campaign_id)
        
        if not campaign:
            flash('Campaign not found', 'error')
            return redirect(url_for('campaigns_page'))
        
        performance = MarketingService.get_campaign_performance(campaign_id)
        
        return render_template('campaign_detail.html', 
                             user=user, 
                             campaign=campaign,
                             performance=performance)
    
    @app.route('/analytics')
    @login_required
    def analytics_page():
        """Marketing analytics page"""
        user = get_current_user()
        analytics = MarketingService.get_analytics_overview()
        engagement = MarketingService.get_engagement_metrics(days=30)
        top_campaigns = MarketingService.get_top_performing_campaigns(limit=5)
        
        return render_template('analytics.html', 
                             user=user, 
                             analytics=analytics,
                             engagement=engagement,
                             top_campaigns=top_campaigns)
    
    # AUTH API ROUTES
    @app.route('/api/auth/register', methods=['POST'])
    def api_register():
        """Register new user"""
        data = request.get_json()
        
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        email = data.get('email')
        password = data.get('password')
        full_name = data.get('full_name')
        
        if not email or not password:
            return jsonify({'success': False, 'error': 'Email and password required'}), 400
        
        user, error = AuthService.register_user(email, password, full_name)
        
        if error:
            return jsonify({'success': False, 'error': error}), 400
        
        token, user_data, _ = AuthService.login_user(email, password)
        
        response = make_response(jsonify({'success': True, 'user': user_data}))
        response.set_cookie('auth_token', token, httponly=True, samesite='Lax')
        return response
    
    @app.route('/api/auth/login', methods=['POST'])
    def api_login():
        """Login user"""
        data = request.get_json()
        
        if not data:
            return jsonify({'success': False, 'error': 'No data provided'}), 400
        
        email = data.get('email')
        password = data.get('password')
        remember_me = data.get('remember_me', False)
        
        if not email or not password:
            return jsonify({'success': False, 'error': 'Email and password required'}), 400
        
        token, user, error = AuthService.login_user(email, password, remember_me)
        
        if error:
            return jsonify({'success': False, 'error': error}), 401
        
        response = make_response(jsonify({'success': True, 'user': user}))
        max_age = 30 * 24 * 60 * 60 if remember_me else None
        response.set_cookie('auth_token', token, httponly=True, samesite='Lax', max_age=max_age)
        return response
    
    @app.route('/api/auth/logout', methods=['POST'])
    def api_logout():
        """Logout user"""
        token = request.cookies.get('auth_token')
        if token:
            AuthService.logout_user(token)
        response = make_response(jsonify({'success': True}))
        response.delete_cookie('auth_token')
        return response
    
    @app.route('/api/auth/logout-all', methods=['POST'])
    @login_required
    def api_logout_all():
        """Logout from all devices"""
        user = get_current_user()
        count = AuthService.logout_all_sessions(user['id'])
        response = make_response(jsonify({'success': True, 'sessions_logged_out': count}))
        response.delete_cookie('auth_token')
        return response
    
    # CONTACTS API ROUTES
    @app.route('/api/contacts', methods=['GET'])
    @login_required
    def api_get_contacts():
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 20, type=int)
        search = request.args.get('search', '')
        status = request.args.get('status', '')
        segment_id = request.args.get('segment_id', '')
        
        contacts_data = MarketingService.get_contacts(
            page=page, per_page=per_page,
            search=search if search else None,
            status=status if status else None,
            segment_id=segment_id if segment_id else None
        )
        return jsonify({'success': True, **contacts_data})
    
    @app.route('/api/contacts', methods=['POST'])
    @login_required
    def api_create_contact():
        data = request.get_json()
        if not data or not data.get('email'):
            return jsonify({'success': False, 'error': 'Email is required'}), 400
        contact, error = MarketingService.create_contact(**data)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'contact': contact})
    
    @app.route('/api/contacts/<contact_id>', methods=['PUT'])
    @login_required
    def api_update_contact(contact_id):
        data = request.get_json()
        contact, error = MarketingService.update_contact(contact_id, **data)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'contact': contact})
    
    @app.route('/api/contacts/<contact_id>', methods=['DELETE'])
    @login_required
    def api_delete_contact(contact_id):
        success, error = MarketingService.delete_contact(contact_id)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True})
    
    @app.route('/api/contacts/stats', methods=['GET'])
    @login_required
    def api_contact_stats():
        stats = MarketingService.get_contact_stats()
        return jsonify({'success': True, 'stats': stats})
    
    # SEGMENTS API ROUTES
    @app.route('/api/segments', methods=['GET'])
    @login_required
    def api_get_segments():
        page = request.args.get('page', 1, type=int)
        segments_data = MarketingService.get_segments(page=page)
        return jsonify({'success': True, **segments_data})
    
    @app.route('/api/segments', methods=['POST'])
    @login_required
    def api_create_segment():
        data = request.get_json()
        user = get_current_user()
        if not data or not data.get('name'):
            return jsonify({'success': False, 'error': 'Segment name is required'}), 400
        segment, error = MarketingService.create_segment(
            name=data['name'],
            description=data.get('description'),
            criteria=data.get('criteria', {}),
            is_dynamic=data.get('is_dynamic', True),
            user_id=user['id']
        )
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'segment': segment})
    
    @app.route('/api/segments/<segment_id>', methods=['GET'])
    @login_required
    def api_get_segment(segment_id):
        segment = MarketingService.get_segment(segment_id)
        if not segment:
            return jsonify({'success': False, 'error': 'Segment not found'}), 404
        return jsonify({'success': True, 'segment': segment})
    
    @app.route('/api/segments/<segment_id>', methods=['PUT'])
    @login_required
    def api_update_segment(segment_id):
        data = request.get_json()
        segment, error = MarketingService.update_segment(segment_id, **data)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'segment': segment})
    
    @app.route('/api/segments/<segment_id>', methods=['DELETE'])
    @login_required
    def api_delete_segment(segment_id):
        success, error = MarketingService.delete_segment(segment_id)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True})
    
    @app.route('/api/segments/<segment_id>/contacts', methods=['GET'])
    @login_required
    def api_get_segment_contacts(segment_id):
        page = request.args.get('page', 1, type=int)
        contacts_data = MarketingService.get_segment_contacts(segment_id, page=page)
        return jsonify({'success': True, **contacts_data})
    
    @app.route('/api/segments/<segment_id>/contacts/<contact_id>', methods=['POST'])
    @login_required
    def api_add_contact_to_segment(segment_id, contact_id):
        """Add a contact to a segment"""
        success, error = MarketingService.add_contact_to_segment(segment_id, contact_id)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'message': 'Contact added to segment'})
    
    @app.route('/api/segments/<segment_id>/contacts/<contact_id>', methods=['DELETE'])
    @login_required
    def api_remove_contact_from_segment(segment_id, contact_id):
        """Remove a contact from a segment"""
        success, error = MarketingService.remove_contact_from_segment(segment_id, contact_id)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'message': 'Contact removed from segment'})
    
    # CAMPAIGNS API ROUTES
    @app.route('/api/campaigns', methods=['GET'])
    @login_required
    def api_get_campaigns():
        page = request.args.get('page', 1, type=int)
        status = request.args.get('status', '')
        campaigns_data = MarketingService.get_campaigns(page=page, status=status if status else None)
        return jsonify({'success': True, **campaigns_data})
    
    @app.route('/api/campaigns', methods=['POST'])
    @login_required
    def api_create_campaign():
        data = request.get_json()
        user = get_current_user()
        if not data or not data.get('name'):
            return jsonify({'success': False, 'error': 'Campaign name is required'}), 400
        campaign, error = MarketingService.create_campaign(
            name=data['name'],
            campaign_type=data.get('campaign_type', 'email'),
            description=data.get('description'),
            segment_id=data.get('segment_id'),
            subject=data.get('subject'),
            content_html=data.get('content_html'),
            content_text=data.get('content_text'),
            from_name=data.get('from_name'),
            from_email=data.get('from_email'),
            budget=data.get('budget', 0),
            user_id=user['id']
        )
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'campaign': campaign})
    
    @app.route('/api/campaigns/<campaign_id>', methods=['GET'])
    @login_required
    def api_get_campaign(campaign_id):
        campaign = MarketingService.get_campaign(campaign_id)
        if not campaign:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404
        return jsonify({'success': True, 'campaign': campaign})
    
    @app.route('/api/campaigns/<campaign_id>', methods=['PUT'])
    @login_required
    def api_update_campaign(campaign_id):
        data = request.get_json()
        campaign, error = MarketingService.update_campaign(campaign_id, **data)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'campaign': campaign})
    
    @app.route('/api/campaigns/<campaign_id>', methods=['DELETE'])
    @login_required
    def api_delete_campaign(campaign_id):
        success, error = MarketingService.delete_campaign(campaign_id)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True})
    
    @app.route('/api/campaigns/<campaign_id>/start', methods=['POST'])
    @login_required
    def api_start_campaign(campaign_id):
        campaign, error = MarketingService.start_campaign(campaign_id)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'campaign': campaign})
    
    @app.route('/api/campaigns/<campaign_id>/pause', methods=['POST'])
    @login_required
    def api_pause_campaign(campaign_id):
        campaign, error = MarketingService.pause_campaign(campaign_id)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'campaign': campaign})
    
    @app.route('/api/campaigns/<campaign_id>/complete', methods=['POST'])
    @login_required
    def api_complete_campaign(campaign_id):
        campaign, error = MarketingService.complete_campaign(campaign_id)
        if error:
            return jsonify({'success': False, 'error': error}), 400
        return jsonify({'success': True, 'campaign': campaign})
    
    @app.route('/api/campaigns/<campaign_id>/performance', methods=['GET'])
    @login_required
    def api_campaign_performance(campaign_id):
        performance = MarketingService.get_campaign_performance(campaign_id)
        if not performance:
            return jsonify({'success': False, 'error': 'Campaign not found'}), 404
        return jsonify({'success': True, 'performance': performance})
    
    @app.route('/api/campaigns/stats', methods=['GET'])
    @login_required
    def api_campaign_stats():
        stats = MarketingService.get_campaign_stats()
        return jsonify({'success': True, 'stats': stats})
    
    # ANALYTICS API ROUTES
    @app.route('/api/analytics/overview', methods=['GET'])
    @login_required
    def api_analytics_overview():
        analytics = MarketingService.get_analytics_overview()
        return jsonify({'success': True, 'analytics': analytics})
    
    @app.route('/api/analytics/engagement', methods=['GET'])
    @login_required
    def api_analytics_engagement():
        days = request.args.get('days', 30, type=int)
        engagement = MarketingService.get_engagement_metrics(days=days)
        return jsonify({'success': True, 'engagement': engagement})
    
    @app.route('/api/analytics/top-campaigns', methods=['GET'])
    @login_required
    def api_top_campaigns():
        limit = request.args.get('limit', 5, type=int)
        campaigns = MarketingService.get_top_performing_campaigns(limit=limit)
        return jsonify({'success': True, 'campaigns': campaigns})
    
    # TRACKING ROUTES
    @app.route('/track/open/<campaign_id>/<contact_id>')
    def track_open(campaign_id, contact_id):
        MarketingService.track_email_open(campaign_id, contact_id)
        return '', 204
    
    @app.route('/track/click/<campaign_id>/<contact_id>')
    def track_click(campaign_id, contact_id):
        MarketingService.track_email_click(campaign_id, contact_id)
        redirect_url = request.args.get('url', '/')
        return redirect(redirect_url)
    
    # UNSUBSCRIBE ROUTES
    @app.route('/unsubscribe/<campaign_id>/<contact_id>')
    def unsubscribe_page(campaign_id, contact_id):
        """Show unsubscribe confirmation page"""
        # Get contact info for display
        from models.models import Contact, Campaign
        contact = Contact.query.get(contact_id)
        campaign = Campaign.query.get(campaign_id)
        
        return render_template('unsubscribe.html', 
                             campaign_id=campaign_id,
                             contact_id=contact_id,
                             contact=contact,
                             campaign=campaign)
    
    @app.route('/unsubscribe/<campaign_id>/<contact_id>/confirm', methods=['POST'])
    def unsubscribe_confirm(campaign_id, contact_id):
        """Process unsubscribe request"""
        success, error = MarketingService.unsubscribe_contact(campaign_id, contact_id)
        
        if success:
            flash('You have been successfully unsubscribed from our mailing list.', 'success')
        else:
            flash(f'Error: {error}', 'error')
        
        return redirect(url_for('unsubscribe_success'))
    
    @app.route('/unsubscribe/success')
    def unsubscribe_success():
        """Show unsubscribe success page"""
        return render_template('unsubscribe_success.html')
    
    # ERROR HANDLERS
    @app.errorhandler(404)
    def not_found(error):
        if request.is_json:
            return jsonify({'success': False, 'error': 'Not found'}), 404
        return render_template('errors/404.html'), 404
    
    @app.errorhandler(500)
    def server_error(error):
        if request.is_json:
            return jsonify({'success': False, 'error': 'Internal server error'}), 500
        return render_template('errors/500.html'), 500
    
    # TEMPLATE FILTERS
    @app.template_filter('datetime')
    def format_datetime(value):
        if value is None:
            return ''
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value.replace('Z', '+00:00'))
            except:
                return value
        return value.strftime('%b %d, %Y %H:%M')
    
    @app.template_filter('date')
    def format_date(value):
        if value is None:
            return ''
        if isinstance(value, str):
            try:
                value = datetime.fromisoformat(value.replace('Z', '+00:00'))
            except:
                return value
        return value.strftime('%b %d, %Y')
    
    @app.template_filter('currency')
    def format_currency(value):
        if value is None:
            return '$0.00'
        return f'${value:,.2f}'
    
    @app.template_filter('percentage')
    def format_percentage(value):
        if value is None:
            return '0%'
        return f'{value:.1f}%'


# MAIN
app = create_app()

if __name__ == '__main__':
    app.run(debug=True, port=5000)