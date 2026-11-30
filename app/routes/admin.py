from flask import Blueprint, render_template, request, flash, redirect, url_for, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from datetime import datetime
from hashlib import sha256
import os
from urllib.parse import urlsplit
from app import db
from app.models import Video, Testimonial, Post, Contact, CaseStudy, ClientLogo, SiteSettings, SocialPost
from config import Config
from app.utils import generate_slug

bp = Blueprint('admin', __name__)

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

@bp.before_request
@login_required
def require_admin():
    """Ensure only admin users can access admin routes"""
    if not current_user.is_authenticated or not current_user.is_admin:
        flash('Access denied. Admin privileges required.', 'error')
        return redirect(url_for('main.index'))

@bp.route('/dashboard')
def dashboard():
    """Admin dashboard showing overview of content"""
    # Calculate total views from all videos
    total_views = db.session.query(db.func.sum(Video.views)).scalar() or 0
    
    stats = {
        'total_videos': Video.query.count(),
        'total_views': total_views,
        'total_testimonials': Testimonial.query.count(),
        'total_messages': Contact.query.count(),
        'unread_messages': Contact.query.filter_by(status='unread').count()
    }
    
    recent_videos = Video.query.order_by(Video.created_at.desc()).limit(5).all()
    recent_testimonials = Testimonial.query.order_by(Testimonial.created_at.desc()).limit(5).all()
    recent_messages = Contact.query.filter_by(status='unread')\
        .order_by(Contact.created_at.desc()).limit(5).all()
    recent_posts = Post.query.order_by(Post.created_at.desc()).limit(5).all()
    
    # Generate dummy chart data for weekly statistics
    chart_data = {
        'labels': ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'],
        'views': [12, 19, 3, 5, 2, 3, 15],
        'messages': [5, 8, 2, 4, 1, 6, 10]
    }
    
    return render_template('admin/dashboard.html',
                         stats=stats,
                         recent_videos=recent_videos,
                         recent_testimonials=recent_testimonials,
                         recent_messages=recent_messages,
                         recent_posts=recent_posts,
                         chart_data=chart_data)

@bp.route('/site-settings', methods=['GET', 'POST'])
def site_settings():
    """Edit the public site identity, default SEO, and homepage content."""
    settings = SiteSettings.query.first()
    if settings is None:
        settings = SiteSettings()
        db.session.add(settings)
        db.session.commit()

    if request.method == 'POST':
        fields = (
            ('site_name', 120), ('brand_tagline', 180), ('seo_title', 180),
            ('seo_description', 320), ('homepage_eyebrow', 180),
            ('homepage_headline', 220), ('homepage_support', 240),
            ('homepage_intro', 2000), ('homepage_photo_url', 500),
            ('featured_video_title', 200), ('featured_video_description', 500),
            ('featured_video_url', 500),
        )
        values = {key: request.form.get(key, '').strip() for key, _ in fields}
        if any(not values[key] for key, _ in fields if key != 'homepage_photo_url'):
            flash('Complete each required field before saving.', 'error')
            return render_template('admin/site_settings.html', settings=settings), 400
        if any(len(values[key]) > limit for key, limit in fields):
            flash('One or more fields exceed the allowed length.', 'error')
            return render_template('admin/site_settings.html', settings=settings), 400

        photo_url = values['homepage_photo_url']
        if photo_url and not (photo_url.startswith('/static/') or photo_url.startswith('https://')):
            flash('Use a site /static/ image path or an HTTPS image URL for the portrait.', 'error')
            return render_template('admin/site_settings.html', settings=settings), 400
        parsed_video_url = urlsplit(values['featured_video_url'])
        video_host = parsed_video_url.netloc.lower()
        if parsed_video_url.scheme.lower() != 'https' or video_host not in ('youtube.com', 'www.youtube.com', 'm.youtube.com', 'youtu.be', 'www.youtu.be'):
            flash('The featured video link must be a YouTube URL.', 'error')
            return render_template('admin/site_settings.html', settings=settings), 400

        for key, _ in fields:
            setattr(settings, key, values[key])
        try:
            db.session.commit()
            flash('Site settings saved. The public site now uses these values.', 'success')
            return redirect(url_for('admin.site_settings'))
        except Exception:
            db.session.rollback()
            flash('Could not save site settings. Please try again.', 'error')

    return render_template('admin/site_settings.html', settings=settings)

@bp.route('/social-posts', methods=['GET', 'POST'])
def social_posts():
    """Manually curate LinkedIn and Instagram links for the homepage feed."""
    if request.method == 'POST':
        platform = request.form.get('platform', '').strip().lower()
        permalink = request.form.get('permalink', '').strip()
        caption = request.form.get('caption', '').strip()
        media_url = request.form.get('media_url', '').strip()
        published_date = request.form.get('published_date', '').strip()
        parsed = urlsplit(permalink)
        host = (parsed.hostname or '').lower()
        allowed_hosts = {
            'linkedin': ('linkedin.com',),
            'instagram': ('instagram.com',),
        }
        valid_host = platform in allowed_hosts and any(
            host == domain or host.endswith('.' + domain)
            for domain in allowed_hosts.get(platform, ())
        )
        if parsed.scheme != 'https' or not valid_host:
            flash('Enter a public HTTPS post URL from LinkedIn or Instagram that matches the selected platform.', 'error')
            return redirect(url_for('admin.social_posts'))
        if len(permalink) > 1000 or len(caption) > 10000 or len(media_url) > 2048:
            flash('One of the values is too long. Please shorten it and try again.', 'error')
            return redirect(url_for('admin.social_posts'))
        if media_url:
            media_parts = urlsplit(media_url)
            if not (media_url.startswith('/static/') or (media_parts.scheme == 'https' and media_parts.netloc)):
                flash('Use a /static/ image path or an HTTPS image URL.', 'error')
                return redirect(url_for('admin.social_posts'))
        try:
            published_at = datetime.strptime(published_date, '%Y-%m-%d') if published_date else datetime.utcnow()
        except ValueError:
            flash('Enter a valid post date.', 'error')
            return redirect(url_for('admin.social_posts'))

        external_id = 'manual:' + sha256(permalink.encode('utf-8')).hexdigest()
        post = SocialPost.query.filter_by(platform=platform, external_id=external_id).first()
        if post is None:
            post = SocialPost(platform=platform, external_id=external_id)
            db.session.add(post)
        post.permalink = permalink
        post.caption = caption
        post.media_url = media_url or None
        post.thumbnail_url = media_url or None
        post.media_type = 'IMAGE' if media_url else None
        post.media_product_type = 'REELS' if platform == 'instagram' and '/reel/' in permalink.lower() else None
        post.published_at = published_at
        post.synced_at = datetime.utcnow()
        post.is_visible = True
        try:
            db.session.commit()
            flash('Social post saved. It is now eligible to appear in the homepage feed.', 'success')
        except Exception:
            db.session.rollback()
            flash('Could not save this social post. Please try again.', 'error')
        return redirect(url_for('admin.social_posts'))

    posts = SocialPost.query.order_by(SocialPost.published_at.desc()).all()
    return render_template('admin/social_posts.html', social_posts=posts)

@bp.route('/social-post/<int:id>/toggle', methods=['POST'])
def toggle_social_post(id):
    post = SocialPost.query.get_or_404(id)
    post.is_visible = not post.is_visible
    db.session.commit()
    flash('Social post visibility updated.', 'success')
    return redirect(url_for('admin.social_posts'))

@bp.route('/social-post/<int:id>/delete', methods=['POST'])
def delete_social_post(id):
    post = SocialPost.query.get_or_404(id)
    try:
        db.session.delete(post)
        db.session.commit()
        flash('Social post removed.', 'success')
    except Exception:
        db.session.rollback()
        flash('Could not remove this social post. Please try again.', 'error')
    return redirect(url_for('admin.social_posts'))

@bp.route('/videos', methods=['GET', 'POST'])
def videos():
    """Manage videos"""
    if request.method == 'POST':
        title = request.form.get('title')
        description = request.form.get('description')
        video_url = request.form.get('video_url')
        category = request.form.get('category')
        status = request.form.get('status', 'draft')
        thumbnail = request.files.get('thumbnail')
        
        if not all([title, video_url]):
            flash('Title and video URL are required', 'error')
            return redirect(url_for('admin.videos'))
            
        thumbnail_url = None
        if thumbnail and allowed_file(thumbnail.filename):
            filename = secure_filename(thumbnail.filename)
            thumbnail.save(os.path.join(Config.UPLOAD_FOLDER, filename))
            thumbnail_url = f'/static/uploads/{filename}'
            
        video = Video(
            title=title,
            slug=generate_slug(title),
            description=description,
            video_url=video_url,
            thumbnail_url=thumbnail_url,
            category=category,
            status=status,
            published_at=datetime.utcnow() if status == 'published' else None
        )
        
        try:
            db.session.add(video)
            db.session.commit()
            flash('Video added successfully', 'success')
        except Exception:
            db.session.rollback()
            flash('Error adding video', 'error')
            
        return redirect(url_for('admin.videos'))
        
    videos = Video.query.order_by(Video.created_at.desc()).all()
    return render_template('admin/videos.html', videos=videos)

@bp.route('/video/<int:id>', methods=['GET', 'POST'])
def edit_video(id):
    video = Video.query.get_or_404(id)
    if request.method == 'GET':
        return {
            'id': video.id, 'title': video.title, 'video_url': video.video_url,
            'thumbnail_url': video.thumbnail_url, 'category': video.category,
            'description': video.description or '',
        }
    title = request.form.get('title', '').strip()
    video_url = request.form.get('video_url', '').strip()
    if not title or not video_url:
        flash('Title and video URL are required.', 'error')
        return redirect(url_for('admin.videos'))
    video.title = title
    video.slug = generate_slug(title)
    video.video_url = video_url
    video.thumbnail_url = request.form.get('thumbnail_url', '').strip() or None
    video.category = request.form.get('category', video.category)
    video.description = request.form.get('description', '').strip()
    try:
        db.session.commit()
        flash('Video updated successfully.', 'success')
    except Exception:
        db.session.rollback()
        flash('Could not update this video.', 'error')
    return redirect(url_for('admin.videos'))

@bp.route('/testimonials', methods=['GET', 'POST'])
def testimonials():
    """Manage testimonials"""
    if request.method == 'POST':
        author = request.form.get('author')
        role = request.form.get('role')
        content = request.form.get('content')
        rating = request.form.get('rating')
        status = request.form.get('status', 'pending')
        image = request.files.get('image')
        
        if not all([author, content]):
            flash('Author and content are required', 'error')
            return redirect(url_for('admin.testimonials'))
            
        image_url = request.form.get('image_url', '').strip() or None
        if image_url and urlsplit(image_url).scheme != 'https' and not image_url.startswith('/static/uploads/'):
            flash('Use an HTTPS image URL or upload an image.', 'error')
            return redirect(url_for('admin.testimonials'))
        if image and allowed_file(image.filename):
            filename = secure_filename(image.filename)
            image.save(os.path.join(Config.UPLOAD_FOLDER, filename))
            image_url = f'/static/uploads/{filename}'
            
        testimonial = Testimonial(
            author=author,
            role=role,
            content=content,
            rating=rating,
            status=status,
            image_url=image_url,
            approved_at=datetime.utcnow() if status == 'approved' else None
        )
        
        try:
            db.session.add(testimonial)
            db.session.commit()
            flash('Testimonial added successfully', 'success')
        except Exception:
            db.session.rollback()
            flash('Error adding testimonial', 'error')
            
        return redirect(url_for('admin.testimonials'))
        
    testimonials = Testimonial.query.order_by(Testimonial.created_at.desc()).all()
    return render_template('admin/testimonials.html', testimonials=testimonials)

@bp.route('/testimonial/<int:id>', methods=['GET', 'POST'])
def edit_testimonial(id):
    testimonial = Testimonial.query.get_or_404(id)
    if request.method == 'GET':
        return {
            'id': testimonial.id, 'name': testimonial.author, 'role': testimonial.role or '',
            'image_url': testimonial.image_url or '', 'rating': testimonial.rating or 5,
            'content': testimonial.content,
        }
    author = request.form.get('name', '').strip()
    content = request.form.get('content', '').strip()
    image_url = request.form.get('image_url', '').strip() or None
    try:
        rating = int(request.form.get('rating', testimonial.rating or 5))
    except (TypeError, ValueError):
        rating = 0
    if not author or not content or rating < 1 or rating > 5:
        flash('Enter a name, content, and a rating from 1 to 5.', 'error')
        return redirect(url_for('admin.testimonials'))
    if image_url and urlsplit(image_url).scheme != 'https' and not image_url.startswith('/static/uploads/'):
        flash('Use an HTTPS image URL or upload an image.', 'error')
        return redirect(url_for('admin.testimonials'))
    testimonial.author = author
    testimonial.role = request.form.get('role', '').strip()
    testimonial.content = content
    testimonial.rating = rating
    testimonial.image_url = image_url
    try:
        db.session.commit()
        flash('Testimonial updated successfully.', 'success')
    except Exception:
        db.session.rollback()
        flash('Could not update this testimonial.', 'error')
    return redirect(url_for('admin.testimonials'))

@bp.route('/posts', methods=['GET', 'POST'])
def posts():
    """Manage blog posts"""
    if request.method == 'POST':
        title = request.form.get('title')
        content = request.form.get('content')
        excerpt = request.form.get('excerpt')
        category = request.form.get('category')
        status = request.form.get('status', 'draft')
        image = request.files.get('image')
        
        if not all([title, content]):
            flash('Title and content are required', 'error')
            return redirect(url_for('admin.posts'))
            
        image_url = None
        if image and allowed_file(image.filename):
            filename = secure_filename(image.filename)
            image.save(os.path.join(Config.UPLOAD_FOLDER, filename))
            image_url = f'/static/uploads/{filename}'
            
        post = Post(
            title=title,
            slug=generate_slug(title),
            content=content,
            excerpt=excerpt,
            category=category,
            status=status,
            image_url=image_url,
            author_id=current_user.id,
            published_at=datetime.utcnow() if status == 'published' else None
        )
        
        try:
            db.session.add(post)
            db.session.commit()
            flash('Post added successfully', 'success')
        except Exception:
            db.session.rollback()
            flash('Error adding post', 'error')
            
        return redirect(url_for('admin.posts'))
        
    posts = Post.query.order_by(Post.created_at.desc()).all()
    return render_template('admin/posts.html', posts=posts)

@bp.route('/case-studies', methods=['GET', 'POST'])
def case_studies():
    """Manage case studies"""
    if request.method == 'POST':
        title = request.form.get('title')
        client = request.form.get('client')
        industry = request.form.get('industry')
        description = request.form.get('description')
        challenge = request.form.get('challenge')
        solution = request.form.get('solution')
        results = request.form.get('results')
        status = request.form.get('status', 'draft')
        image = request.files.get('image')
        
        if not all([title, client, industry, description]):
            flash('Title, client, industry and description are required', 'error')
            return redirect(url_for('admin.case_studies'))
            
        image_url = None
        if image and allowed_file(image.filename):
            filename = secure_filename(image.filename)
            image.save(os.path.join(Config.UPLOAD_FOLDER, filename))
            image_url = f'/static/uploads/{filename}'
            
        case_study = CaseStudy(
            title=title,
            slug=generate_slug(title),
            client=client,
            industry=industry,
            description=description,
            challenge=challenge,
            solution=solution,
            results=results,
            status=status,
            image_url=image_url,
            published_at=datetime.utcnow() if status == 'published' else None
        )
        
        try:
            db.session.add(case_study)
            db.session.commit()
            flash('Case study added successfully', 'success')
        except Exception:
            db.session.rollback()
            flash('Error adding case study', 'error')
            
        return redirect(url_for('admin.case_studies'))
        
    case_studies = CaseStudy.query.order_by(CaseStudy.created_at.desc()).all()
    return render_template('admin/case_studies.html', case_studies=case_studies)
    
@bp.route('/client-logos', methods=['GET', 'POST'])
def client_logos():
    """Manage client logos shown in the public proof section."""
    if request.method == 'POST':
        client_name = request.form.get('client_name', '').strip()
        website_url = request.form.get('website_url', '').strip()
        description = request.form.get('description', '').strip()
        status = request.form.get('status', 'active')
        logo = request.files.get('logo')
        try:
            display_order = int(request.form.get('display_order') or 0)
        except ValueError:
            display_order = 0

        if not client_name:
            flash('Client name is required.', 'error')
            return redirect(url_for('admin.client_logos'))
        logo_extension = logo.filename.rsplit('.', 1)[-1].lower() if logo and logo.filename and '.' in logo.filename else ''
        if not logo or not logo.filename or logo_extension not in {'png', 'jpg', 'jpeg', 'gif'}:
            flash('Choose a valid PNG, JPG, or GIF logo image.', 'error')
            return redirect(url_for('admin.client_logos'))

        filename = secure_filename(logo.filename)
        upload_folder = current_app.config.get('UPLOAD_FOLDER', Config.UPLOAD_FOLDER)
        os.makedirs(upload_folder, exist_ok=True)
        logo.save(os.path.join(upload_folder, filename))
        client_logo = ClientLogo(
            client_name=client_name[:100],
            logo_url=f'/static/uploads/{filename}',
            website_url=website_url[:500] or None,
            description=description or None,
            display_order=display_order,
            status=status if status in ('active', 'inactive') else 'active',
        )
        try:
            db.session.add(client_logo)
            db.session.commit()
            flash('Client logo added successfully.', 'success')
        except Exception:
            db.session.rollback()
            flash('Could not save this logo. Please try again.', 'error')
        return redirect(url_for('admin.client_logos'))

    client_logos = ClientLogo.query.order_by(ClientLogo.display_order.asc(), ClientLogo.created_at.desc()).all()
    return render_template('admin/client_logos.html', client_logos=client_logos)

@bp.route('/messages')
def messages():
    """View and manage contact messages"""
    messages = Contact.query.order_by(Contact.created_at.desc()).all()
    return render_template('admin/messages.html', messages=messages)

@bp.route('/message/<int:id>', methods=['GET'])
def get_message(id):
    message = Contact.query.get_or_404(id)
    return {
        'id': message.id,
        'name': message.name,
        'email': message.email,
        'message': message.message,
        'status': message.status,
        'created_at': message.created_at.isoformat(),
    }

@bp.route('/message/<int:id>/status/<status>', methods=['POST'])
def update_message_status(id, status):
    """Update message status"""
    message = Contact.query.get_or_404(id)
    if status not in ['unread', 'read', 'archived']:
        flash('Invalid status', 'error')
        return redirect(url_for('admin.messages'))
        
    message.status = status
    if status == 'read' and not message.read_at:
        message.read_at = datetime.utcnow()
    db.session.commit()
    return redirect(url_for('admin.messages'))

@bp.route('/message/<int:id>/toggle-response', methods=['POST'])
def toggle_message_response(id):
    """Toggle message responded status"""
    message = Contact.query.get_or_404(id)
    message.responded = not message.responded
    message.response_sent_at = datetime.utcnow() if message.responded else None
    db.session.commit()
    return redirect(url_for('admin.messages'))

@bp.route('/message/<int:id>/delete', methods=['POST'])
def delete_message(id):
    return delete_resource(Contact, id, 'admin.messages')

def delete_resource(model, id, redirect_endpoint):
    """Generic delete function for any resource"""
    resource = model.query.get_or_404(id)
    try:
        db.session.delete(resource)
        db.session.commit()
        flash(f'{model.__name__} deleted successfully', 'success')
    except Exception:
        db.session.rollback()
        flash(f'Error deleting {model.__name__}', 'error')
    return redirect(url_for(redirect_endpoint))

@bp.route('/video/<int:id>/delete', methods=['POST'])
def delete_video(id):
    """Delete a video"""
    return delete_resource(Video, id, 'admin.videos')

@bp.route('/testimonial/<int:id>/delete', methods=['POST'])
def delete_testimonial(id):
    """Delete a testimonial"""
    return delete_resource(Testimonial, id, 'admin.testimonials')

@bp.route('/post/<int:id>/delete', methods=['POST'])
def delete_post(id):
    """Delete a blog post"""
    return delete_resource(Post, id, 'admin.posts')

@bp.route('/case-study/<int:id>/delete', methods=['POST'])
def delete_case_study(id):
    """Delete a case study"""
    return delete_resource(CaseStudy, id, 'admin.case_studies')

@bp.route('/client-logo/<int:id>/delete', methods=['POST'])
def delete_client_logo(id):
    """Delete a client logo"""
    return delete_resource(ClientLogo, id, 'admin.client_logos')


@bp.route('/client-logo/<int:id>/toggle-status', methods=['POST'])
def toggle_client_logo_status(id):
    """Toggle client logo status between active and inactive"""
    logo = ClientLogo.query.get_or_404(id)
    logo.status = 'inactive' if logo.status == 'active' else 'active'
    db.session.commit()
    flash(f'Client logo status updated to {logo.status}', 'success')
    return redirect(url_for('admin.client_logos'))
