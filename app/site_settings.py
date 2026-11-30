"""Shared defaults and safe access for editable site settings."""
from types import SimpleNamespace

from flask import current_app

from app import db
from app.models import SiteSettings


DEFAULTS = {
    'site_name': 'Mayur Prabhune',
    'brand_tagline': 'AI · LEARNING · ENABLEMENT',
    'seo_title': 'AI Trainer in India | AI Workshops & Sales Training | Mayur Prabhune',
    'seo_description': 'Mayur Prabhune is an AI trainer based in Pune, offering practical AI workshops and workflow advisory for teams in India, including Mumbai and Indore, plus premium product sales training.',
    'homepage_eyebrow': 'Mayur Prabhune · AI Trainer in India',
    'homepage_headline': 'Practical AI training for teams across India.',
    'homepage_support': 'Corporate AI workshops · Pune, Mumbai & Indore · Premium product sales training',
    'homepage_intro': 'Explore AI awareness, generative AI workshops, workflow use-case discovery, and premium product sales training. Program scope and delivery format are discussed around your team’s needs.',
    'homepage_photo_url': '',
    'featured_video_title': 'ChatGPT for Beginners: Boost Your Productivity in Everyday Life!',
    'featured_video_description': 'A practical introduction to using ChatGPT to support everyday productivity.',
    'featured_video_url': 'https://www.youtube.com/watch?v=f_Px9x503N0',
}


def get_site_settings():
    """Return saved settings or safe defaults if setup/migration is pending."""
    try:
        saved = SiteSettings.query.first()
        if saved:
            return saved
    except Exception as error:
        db.session.rollback()
        current_app.logger.warning('Could not load site settings (%s).', type(error).__name__)
    return SimpleNamespace(**DEFAULTS)
