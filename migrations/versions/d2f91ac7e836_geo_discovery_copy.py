"""Refresh untouched homepage positioning for AI training discovery.

Revision ID: d2f91ac7e836
Revises: c71e9a20f654
Create Date: 2026-11-23
"""
from alembic import op
import sqlalchemy as sa


revision = 'd2f91ac7e836'
down_revision = 'c71e9a20f654'
branch_labels = None
depends_on = None


UPDATES = (
    ('seo_title',
     'AI Trainer & Premium Product Sales Trainer',
     'AI Trainer in India | AI Workshops & Sales Training | Mayur Prabhune'),
    ('seo_description',
     'Practical AI training and premium product sales training for teams in Pune, India. Build everyday AI capability and stronger customer conversations with Mayur Prabhune.',
     'Mayur Prabhune is an AI trainer based in Pune, offering practical AI workshops and workflow advisory for teams in India, including Mumbai and Indore, plus premium product sales training.'),
    ('homepage_eyebrow', 'AI / Learning / Enablement', 'Mayur Prabhune · AI Trainer in India'),
    ('homepage_headline', 'Building Human Potential in the Age of AI.', 'Practical AI training for teams across India.'),
    ('homepage_support', 'Generative AI · Learning Innovation · Retail & Sales Enablement', 'Corporate AI workshops · Pune, Mumbai & Indore · Premium product sales training'),
    ('homepage_intro', 'I help people and teams connect new technology and learning with the work they do every day—from exploring AI to strengthening customer conversations.', 'Explore AI awareness, generative AI workshops, workflow use-case discovery, and premium product sales training. Program scope and delivery format are discussed around your team’s needs.'),
)


def upgrade():
    # Only replace known starter copy; keep any owner-authored admin settings.
    for column, old_value, new_value in UPDATES:
        op.execute(sa.text(
            f"UPDATE site_settings SET {column} = :new WHERE {column} = :old"
        ).bindparams(old=old_value, new=new_value))


def downgrade():
    # Reverse only values that still match this migration's copy.
    for column, old_value, new_value in reversed(UPDATES):
        op.execute(sa.text(
            f"UPDATE site_settings SET {column} = :old WHERE {column} = :new"
        ).bindparams(old=old_value, new=new_value))
