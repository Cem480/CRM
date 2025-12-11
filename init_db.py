
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app
from models.models import db, User, Contact, Segment, Campaign, SegmentMembership, ContactStatus, CampaignType, CampaignStatus
from services.auth_service import AuthService
import random
from datetime import datetime, timedelta, timezone


def init_database():
    """Initialize database with tables and sample data"""
    app = create_app('development')
    
    with app.app_context():
        # Create all tables
        print("Creating database tables...")
        db.create_all()
        print("âœ“ Tables created successfully")
        
        # Check if data already exists
        if User.query.first():
            print("! Database already contains data. Skipping sample data creation.")
            print("  To reset, drop the database and run this script again.")
            return
        
        # Create sample users
        print("\nCreating sample users...")
        users = []
        
        # Admin user
        admin, _ = AuthService.register_user(
            email='admin@nexuscrm.com',
            password='Admin123!',
            full_name='Admin User',
            role='admin'
        )
        users.append(admin)
        print(f"  âœ“ Admin: admin@nexuscrm.com / Admin123!")
        
        # Marketer user
        marketer, _ = AuthService.register_user(
            email='marketer@nexuscrm.com',
            password='Marketer123!',
            full_name='Marketing Manager',
            role='marketer'
        )
        users.append(marketer)
        print(f"  âœ“ Marketer: marketer@nexuscrm.com / Marketer123!")
        
        # Create sample contacts
        print("\nCreating sample contacts...")
        contacts = []
        
        first_names = ['John', 'Jane', 'Michael', 'Emily', 'David', 'Sarah', 'James', 'Emma', 'Robert', 'Olivia',
                      'William', 'Ava', 'Richard', 'Sophia', 'Thomas', 'Isabella', 'Charles', 'Mia', 'Daniel', 'Charlotte']
        last_names = ['Smith', 'Johnson', 'Williams', 'Brown', 'Jones', 'Garcia', 'Miller', 'Davis', 'Rodriguez', 'Martinez',
                     'Wilson', 'Anderson', 'Taylor', 'Thomas', 'Moore', 'Jackson', 'Martin', 'Lee', 'Thompson', 'White']
        companies = ['Acme Corp', 'TechStart Inc', 'Global Solutions', 'Innovate Labs', 'Digital Dynamics', 
                    'Cloud Nine', 'Data Driven', 'Smart Systems', 'Future Tech', 'Peak Performance']
        countries = ['United States', 'United Kingdom', 'Canada', 'Germany', 'Australia']
        cities = {
            'United States': ['New York', 'Los Angeles', 'Chicago', 'Houston', 'Phoenix'],
            'United Kingdom': ['London', 'Manchester', 'Birmingham', 'Leeds', 'Glasgow'],
            'Canada': ['Toronto', 'Vancouver', 'Montreal', 'Calgary', 'Ottawa'],
            'Germany': ['Berlin', 'Munich', 'Hamburg', 'Frankfurt', 'Cologne'],
            'Australia': ['Sydney', 'Melbourne', 'Brisbane', 'Perth', 'Adelaide']
        }
        
        for i in range(100):
            country = random.choice(countries)
            city = random.choice(cities[country])
            
            contact = Contact(
                email=f"contact{i+1}@example.com",
                first_name=random.choice(first_names),
                last_name=random.choice(last_names),
                company=random.choice(companies),
                country=country,
                city=city,
                lead_score=random.randint(10, 100),
                total_purchases=random.randint(0, 20),
                email_opens=random.randint(0, 50),
                email_clicks=random.randint(0, 20),
                status=random.choice([ContactStatus.ACTIVE, ContactStatus.ACTIVE, ContactStatus.ACTIVE, ContactStatus.INACTIVE]),
                tags=['newsletter'] if random.random() > 0.5 else [],
                created_at=datetime.now(timezone.utc) - timedelta(days=random.randint(0, 365))
            )
            db.session.add(contact)
            contacts.append(contact)
        
        db.session.commit()
        print(f"  âœ“ Created {len(contacts)} sample contacts")
        
        # Create sample segments
        print("\nCreating sample segments...")
        admin_user = User.query.filter_by(email='admin@nexuscrm.com').first()
        
        segments_data = [
            {
                'name': 'VIP Customers',
                'description': 'High-value customers with lead score above 80',
                'criteria': {'lead_score_min': 80},
                'is_dynamic': True
            },
            {
                'name': 'US Customers',
                'description': 'All customers in the United States',
                'criteria': {'country': 'United States'},
                'is_dynamic': True
            },
            {
                'name': 'Active Buyers',
                'description': 'Customers with at least 5 purchases',
                'criteria': {'total_purchases_min': 5},
                'is_dynamic': True
            },
            {
                'name': 'Newsletter Subscribers',
                'description': 'Contacts tagged with newsletter',
                'criteria': {'tags': ['newsletter']},
                'is_dynamic': True
            }
        ]
        
        segments = []
        for seg_data in segments_data:
            segment = Segment(
                name=seg_data['name'],
                description=seg_data['description'],
                criteria=seg_data['criteria'],
                is_dynamic=seg_data['is_dynamic'],
                created_by_id=admin_user.id
            )
            db.session.add(segment)
            segments.append(segment)
        
        db.session.commit()
        
        # Add contacts to segments based on criteria
        for segment in segments:
            criteria = segment.criteria
            matching_contacts = Contact.query
            
            if criteria.get('lead_score_min'):
                matching_contacts = matching_contacts.filter(Contact.lead_score >= criteria['lead_score_min'])
            if criteria.get('country'):
                matching_contacts = matching_contacts.filter(Contact.country == criteria['country'])
            if criteria.get('total_purchases_min'):
                matching_contacts = matching_contacts.filter(Contact.total_purchases >= criteria['total_purchases_min'])
            
            for contact in matching_contacts.all():
                membership = SegmentMembership(segment_id=segment.id, contact_id=contact.id)
                db.session.add(membership)
            
            segment.contact_count = matching_contacts.count()
        
        db.session.commit()
        print(f"  âœ“ Created {len(segments)} segments with memberships")
        
        # Create sample campaigns
        print("\nCreating sample campaigns...")
        
        campaigns_data = [
            {
                'name': 'Summer Sale 2025',
                'campaign_type': CampaignType.EMAIL,
                'status': CampaignStatus.COMPLETED,
                'description': 'Massive summer sale with up to 50% off',
                'subject': 'Summer Sale - Up to 50% Off!',
                'from_name': 'NexusCRM Team',
                'from_email': 'sales@nexuscrm.com',
                'content_html': '<h1>Summer Sale!</h1><p>Get up to 50% off on all products. Limited time offer!</p>',
                'budget': 5000,
                'total_sent': 5000,
                'total_delivered': 4850,
                'total_opens': 2100,
                'total_clicks': 420,
                'total_conversions': 85,
                'revenue_generated': 12500
            },
            {
                'name': 'Welcome Series',
                'campaign_type': CampaignType.EMAIL,
                'status': CampaignStatus.ACTIVE,
                'description': 'Automated welcome email for new subscribers',
                'subject': 'Welcome to NexusCRM!',
                'from_name': 'NexusCRM',
                'from_email': 'hello@nexuscrm.com',
                'content_html': '<h1>Welcome!</h1><p>Thank you for joining NexusCRM. We are excited to have you!</p>',
                'budget': 1000,
                'total_sent': 1200,
                'total_delivered': 1180,
                'total_opens': 650,
                'total_clicks': 180,
                'total_conversions': 25,
                'revenue_generated': 3500
            },
            {
                'name': 'Q4 Newsletter',
                'campaign_type': CampaignType.EMAIL,
                'status': CampaignStatus.DRAFT,
                'description': 'Quarterly newsletter with product updates',
                'subject': 'Q4 Product Updates & News',
                'from_name': 'NexusCRM Team',
                'from_email': 'newsletter@nexuscrm.com',
                'content_html': '<h1>Q4 Newsletter</h1><p>Check out our latest product updates!</p>',
                'budget': 500
            },
            {
                'name': 'Black Friday Promo',
                'campaign_type': CampaignType.EMAIL,
                'status': CampaignStatus.SCHEDULED,
                'description': 'Black Friday special offers',
                'subject': 'Black Friday Deals Inside!',
                'from_name': 'NexusCRM',
                'from_email': 'deals@nexuscrm.com',
                'content_html': '<h1>Black Friday!</h1><p>Exclusive deals just for you!</p>',
                'budget': 3000,
                'scheduled_at': datetime.now(timezone.utc) + timedelta(days=30)
            }
        ]
        
        for camp_data in campaigns_data:
            campaign = Campaign(
                name=camp_data['name'],
                campaign_type=camp_data['campaign_type'],
                status=camp_data['status'],
                description=camp_data.get('description'),
                subject=camp_data.get('subject'),
                from_name=camp_data.get('from_name'),
                from_email=camp_data.get('from_email'),
                content_html=camp_data.get('content_html'),
                budget=camp_data.get('budget', 0),
                total_sent=camp_data.get('total_sent', 0),
                total_delivered=camp_data.get('total_delivered', 0),
                total_opens=camp_data.get('total_opens', 0),
                total_clicks=camp_data.get('total_clicks', 0),
                total_conversions=camp_data.get('total_conversions', 0),
                revenue_generated=camp_data.get('revenue_generated', 0),
                scheduled_at=camp_data.get('scheduled_at'),
                segment_id=segments[0].id if segments else None,
                created_by_id=admin_user.id
            )
            db.session.add(campaign)
        
        db.session.commit()
        print(f"  âœ“ Created {len(campaigns_data)} sample campaigns")
        
        print("\n" + "="*50)
        print("Database initialization complete!")
        print("="*50)
        print("\nYou can now run the application:")
        print("  python app.py")
        print("\nLogin credentials:")
        print("  Admin: admin@nexuscrm.com / Admin123!")
        print("  Marketer: marketer@nexuscrm.com / Marketer123!")


if __name__ == '__main__':
    init_database()