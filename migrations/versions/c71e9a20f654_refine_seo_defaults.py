"""Refine default SEO metadata and correct the featured video label.

Revision ID: c71e9a20f654
Revises: a41b8e73c902
Create Date: 2026-10-22
"""
from alembic import op
import sqlalchemy as sa


revision = 'c71e9a20f654'
down_revision = 'a41b8e73c902'
branch_labels = None
depends_on = None


def upgrade():
    # Update only untouched defaults. Preserve any copy the site owner has
    # already customized in the admin panel.
    op.execute(sa.text("""
        UPDATE site_settings
        SET seo_title = 'AI Trainer & Premium Product Sales Trainer'
        WHERE seo_title = 'AI, Learning & Sales Enablement'
    """))
    op.execute(sa.text("""
        UPDATE site_settings
        SET seo_description = 'Practical AI training and premium product sales training for teams in Pune, India. Build everyday AI capability and stronger customer conversations with Mayur Prabhune.'
        WHERE seo_description = 'Practical AI learning, workforce capability, and sales enablement with Mayur Prabhune.'
    """))
    op.execute(sa.text("""
        UPDATE site_settings
        SET featured_video_title = 'ChatGPT for Beginners: Boost Your Productivity in Everyday Life!'
        WHERE featured_video_title = 'Featured talk on AI leadership'
    """))
    op.execute(sa.text("""
        UPDATE site_settings
        SET featured_video_description = 'A practical introduction to using ChatGPT to support everyday productivity.'
        WHERE featured_video_description = 'Get a glimpse into the world of AI leadership with this featured talk.'
    """))


def downgrade():
    # Do not overwrite admin edits during downgrade; restore only values set by
    # this migration.
    op.execute(sa.text("""
        UPDATE site_settings
        SET seo_title = 'AI, Learning & Sales Enablement'
        WHERE seo_title = 'AI Trainer & Premium Product Sales Trainer'
    """))
    op.execute(sa.text("""
        UPDATE site_settings
        SET seo_description = 'Practical AI learning, workforce capability, and sales enablement with Mayur Prabhune.'
        WHERE seo_description = 'Practical AI training and premium product sales training for teams in Pune, India. Build everyday AI capability and stronger customer conversations with Mayur Prabhune.'
    """))
    op.execute(sa.text("""
        UPDATE site_settings
        SET featured_video_title = 'Featured talk on AI leadership'
        WHERE featured_video_title = 'ChatGPT for Beginners: Boost Your Productivity in Everyday Life!'
    """))
    op.execute(sa.text("""
        UPDATE site_settings
        SET featured_video_description = 'Get a glimpse into the world of AI leadership with this featured talk.'
        WHERE featured_video_description = 'A practical introduction to using ChatGPT to support everyday productivity.'
    """))
